import re
from dataclasses import dataclass
from enum import IntEnum


class RelevanceLevel(IntEnum):
    WRONG_TYPE = 0
    ATTRIBUTE_CONFLICT = 1
    ATTRIBUTE_UNKNOWN = 2
    EXACT_MATCH = 3


@dataclass(frozen=True)
class RankingIntent:
    product_type: str | None = None
    required_attribute: str | None = None


PRODUCT_TYPES = {
    "headphones": (
        r"\b(headphones?|earphones?|earbuds?|headsets?|neckbands?)\b"
    ),
    "laptop": r"\b(laptops?|notebooks?)\b",
    "power_bank": r"\bpower\s*banks?\b",
    "usb_cable": r"\busb\b.*\bcables?\b",
    "smartwatch": r"\bsmart\s*watch(?:es)?\b",
}


PRODUCT_CATEGORIES = {
    "headphones": {
        "inear", "onear", "overear",
        "headsets", "pcheadsets",
    },
    "laptop": {"traditionallaptops"},
    "power_bank": {"powerbanks"},
    "usb_cable": {"usbcables"},
    "smartwatch": {"smartwatches"},
}


ATTRIBUTE_PATTERNS = {
    "wireless": r"\b(wireless|bluetooth|tws)\b",
    "wired": r"\bwired\b",
    "gaming": r"\bgaming\b",
}


class IntentRanker:

    @staticmethod
    def normalize(text: str) -> str:
        return " ".join(text.casefold().split())

    @staticmethod
    def normalize_category(category: str) -> str:
        return re.sub(
            r"[^a-z0-9]", "", category.casefold()
        )

    def understand(self, query: str) -> RankingIntent:
        query = self.normalize(query)

        # Avoid applying single-product rules to ambiguous queries
        matches = [
            product_type
            for product_type, pattern in PRODUCT_TYPES.items()
            if re.search(pattern, query)
        ]

        if len(matches) != 1:
            return RankingIntent()

        product_type = matches[0]
        attribute = None

        if product_type == "headphones":
            wireless = bool(re.search(r"\bwireless\b", query))
            wired = bool(re.search(r"\bwired\b", query))

            if wireless and not wired:
                attribute = "wireless"
            elif wired and not wireless:
                attribute = "wired"

        elif product_type == "laptop":
            if re.search(r"\bgaming\b", query):
                attribute = "gaming"

        return RankingIntent(
            product_type=product_type,
            required_attribute=attribute,
        )

    def score(
        self,
        intent: RankingIntent,
        title: str,
        category: str | None = None,
    ) -> RelevanceLevel:

        if intent.product_type is None:
            return RelevanceLevel.EXACT_MATCH

        title = self.normalize(title)

        # Missing metadata is not evidence of a wrong product type
        if not category:
            return RelevanceLevel.ATTRIBUTE_UNKNOWN

        normalized_category = self.normalize_category(category)

        allowed = PRODUCT_CATEGORIES.get(intent.product_type)

        if allowed is None:
            return RelevanceLevel.ATTRIBUTE_UNKNOWN

        # Category metadata distinguishes products from accessories
        if normalized_category not in allowed:
            return RelevanceLevel.WRONG_TYPE

        attribute = intent.required_attribute

        if attribute is None:
            return RelevanceLevel.EXACT_MATCH

        matched = bool(
            re.search(ATTRIBUTE_PATTERNS[attribute], title)
        )

        opposite = {
            "wireless": "wired",
            "wired": "wireless",
        }.get(attribute)

        conflicting = bool(
            opposite
            and re.search(ATTRIBUTE_PATTERNS[opposite], title)
        )

        if matched and conflicting:
            return RelevanceLevel.ATTRIBUTE_UNKNOWN

        if matched:
            return RelevanceLevel.EXACT_MATCH

        if conflicting:
            return RelevanceLevel.ATTRIBUTE_CONFLICT

        return RelevanceLevel.ATTRIBUTE_UNKNOWN