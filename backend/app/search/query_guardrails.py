
import re

from backend.app.models.query_understanding import (
    QueryUnderstanding,
    QueryAttribute,
    QueryIntent,
)
from backend.app.search.query_filter_extractor import (
    QueryFilterExtractor,
)


SOFT_WORDS = (
    "preferably",
    "ideally",
    "if possible",
    "would be nice",
)

FILTER_ATTRIBUTES = {
    "price",
    "price_range",
    "rating",
    "min_rating",
    "brand",
    "category",
    "currency",
    "stock",
    "in_stock",
    "product_type",
}

USE_CASE_PATTERN = re.compile(
    r"^(?:something|anything|a device|a product)\s+"
    r"(?:to|for|that)\b",
    re.IGNORECASE,
)

UNKNOWN_PATTERN = re.compile(
    r"^(?:what is the capital of|"
    r"who is the president of)\b",
    re.IGNORECASE,
)


class QueryGuardrails:

    def __init__(self):
        self.filter_extractor = QueryFilterExtractor()

    @staticmethod
    def normalize(value: str) -> str:
        # Normalize separators and text for comparison
        value = value.casefold().replace("_", " ")

        return " ".join(re.findall(r"\w+", value))

    def contains_phrase(
        self,
        query: str,
        phrase: str,
    ) -> bool:

        # Match complete words
        query = self.normalize(query)
        phrase = self.normalize(phrase)

        if not phrase:
            return False

        return f" {phrase} " in f" {query} "

    def attribute_is_grounded(
        self,
        query: str,
        attribute: QueryAttribute,
    ) -> bool:

        name = self.normalize(attribute.name)
        value = self.normalize(attribute.value)

        # Reject empty or unsupported values
        if not value or value in {"none", "null", "unknown"}:
            return False

        # Ground positive feature attributes
        if value in {"yes", "true"}:
            return self.contains_phrase(query, name)

        # Ground explicit attribute values
        return self.contains_phrase(query, value)

    def validate_attributes(
        self,
        query: str,
        attributes: list[QueryAttribute],
    ) -> list[QueryAttribute]:

        validated = []
        seen = set()

        for attribute in attributes:

            name = self.normalize(
                attribute.name
            ).replace(" ", "_")

            # Remove duplicated structured fields
            if name in FILTER_ATTRIBUTES:
                continue

            # Remove hallucinated attributes
            if not self.attribute_is_grounded(
                query, attribute
            ):
                continue

            value = self.normalize(attribute.value)
            key = (name, value)

            # Remove duplicate attributes
            if key in seen:
                continue

            seen.add(key)

            constraint = attribute.constraint

            # Correct simple preference expressions
            for word in SOFT_WORDS:
                if self.contains_phrase(
                    query, f"{word} {value}"
                ):
                    constraint = "soft"
                    break

                if self.contains_phrase(
                    query, f"{word} with {value}"
                ):
                    constraint = "soft"
                    break

            validated.append(
                attribute.model_copy(
                    update={"constraint": constraint}
                )
            )

        return validated

    def validate(
        self,
        query: str,
        interpretation: QueryUnderstanding,
        categories: list[str] | None = None,
    ) -> QueryUnderstanding:

        query = query.strip()

        # Replace unverified numeric filters
        filters = self.filter_extractor.extract(query)

        intent = interpretation.intent
        product_type = interpretation.product_type

        # Correct common intent classification errors
        if UNKNOWN_PATTERN.search(query):
            intent = QueryIntent.UNKNOWN

        elif USE_CASE_PATTERN.search(query):
            intent = QueryIntent.USE_CASE_SEARCH

        # Reject unsupported product types
        if product_type and not self.contains_phrase(
            query, product_type
        ):
            product_type = None

        # Validate extracted attributes
        attributes = self.validate_attributes(
            query,
            interpretation.attributes,
        )

        # Validate explicit brand
        brand = interpretation.filters.brand

        if brand and self.contains_phrase(query, brand):
            filters.brand = brand

        # Validate category against supplied taxonomy
        category = interpretation.filters.category

        allowed_categories = {
            self.normalize(item): item
            for item in categories or []
        }

        if category:
            filters.category = allowed_categories.get(
                self.normalize(category)
            )

        # Avoid inferred products for use-case searches
        if intent == QueryIntent.USE_CASE_SEARCH:
            product_type = None
            attributes = []

        # Remove shopping constraints for unknown intent
        if intent == QueryIntent.UNKNOWN:
            product_type = None
            attributes = []
            filters = type(filters)()

        # Preserve retrieval text until safe rewriting
        rewritten_query = query

        return QueryUnderstanding(
            original_query=query,
            rewritten_query=rewritten_query,
            intent=intent,
            product_type=product_type,
            attributes=attributes,
            filters=filters,
        )
