
import re
from decimal import Decimal

from backend.app.models.query_understanding import (
    ExtractedFilters,
)


NUMBER = r"\d+(?:,\d{3})*(?:\.\d+)?"
CURRENCY = r"(?:rupees?|inr|₹|usd|us dollars?)"

AMOUNT = rf"(?:{CURRENCY}\s*)?({NUMBER})(?:\s*{CURRENCY})?"

SOFT_PATTERN = re.compile(
    r"\b(?:preferably|ideally|around|approximately|"
    r"roughly|if possible|would be nice)\b",
    re.IGNORECASE,
)

RATING_PATTERN = re.compile(
    r"\brating\s*(?:above|over|at least|"
    r"greater than|>=|>)\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)

RANGE_PATTERN = re.compile(
    rf"\bbetween\s+{AMOUNT}\s+and\s+{AMOUNT}",
    re.IGNORECASE,
)

MAX_PRICE_PATTERN = re.compile(
    rf"\b(?:under|below|less than|"
    rf"at most|up to)\s+{AMOUNT}",
    re.IGNORECASE,
)

MIN_PRICE_PATTERN = re.compile(
    rf"\b(?:above|over|more than|"
    rf"at least)\s+{AMOUNT}",
    re.IGNORECASE,
)

MAX_SUFFIX_PATTERN = re.compile(
    rf"{AMOUNT}\s+or less\b",
    re.IGNORECASE,
)


class QueryFilterExtractor:

    @staticmethod
    def parse_amount(value: str) -> Decimal:
        # Remove thousands separators
        return Decimal(value.replace(",", ""))

    @staticmethod
    def extract_currency(query: str) -> str | None:
        # Detect explicit currency
        inr = bool(re.search(
            r"\b(?:rupees?|inr)\b|₹",
            query,
            re.IGNORECASE,
        ))

        usd = bool(re.search(
            r"\b(?:usd|us dollars?)\b",
            query,
            re.IGNORECASE,
        ))

        if inr and not usd:
            return "INR"

        if usd and not inr:
            return "USD"

        return None

    def extract(self, query: str) -> ExtractedFilters:

        query = query.lower().strip()

        min_price = None
        max_price = None
        min_rating = None

        # Avoid enforcing ambiguous preferences
        if SOFT_PATTERN.search(query):
            return ExtractedFilters()

        currency = self.extract_currency(query)

        # Extract explicit rating boundary
        rating_match = RATING_PATTERN.search(query)

        if rating_match:
            rating = float(rating_match.group(1))

            if 0 <= rating <= 5:
                min_rating = rating

        # Prevent rating expressions becoming prices
        price_query = RATING_PATTERN.sub("", query)

        # Extract currency-qualified price constraints
        if currency is not None:

            range_match = RANGE_PATTERN.search(price_query)

            if range_match:
                min_price = self.parse_amount(
                    range_match.group(1)
                )

                max_price = self.parse_amount(
                    range_match.group(2)
                )

            else:
                max_match = MAX_PRICE_PATTERN.search(
                    price_query
                )

                min_match = MIN_PRICE_PATTERN.search(
                    price_query
                )

                suffix_match = MAX_SUFFIX_PATTERN.search(
                    price_query
                )

                if max_match:
                    max_price = self.parse_amount(
                        max_match.group(1)
                    )

                elif suffix_match:
                    max_price = self.parse_amount(
                        suffix_match.group(1)
                    )

                if min_match:
                    min_price = self.parse_amount(
                        min_match.group(1)
                    )

        # Reject contradictory price boundaries
        if (
            min_price is not None
            and max_price is not None
            and min_price > max_price
        ):
            min_price = None
            max_price = None

        return ExtractedFilters(
            min_price=min_price,
            max_price=max_price,
            currency=currency,
            min_rating=min_rating,
        )
