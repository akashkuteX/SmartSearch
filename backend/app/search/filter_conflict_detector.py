from typing import Literal

from backend.app.models.query_understanding import (
    ExtractedFilters,
)
from backend.app.models.search import SearchFilters


FilterConflict = Literal[
    "price_range",
    "currency",
    "brand",
]


class FilterConflictDetector:

    def detect(
        self,
        explicit: SearchFilters,
        extracted: ExtractedFilters,
    ) -> list[FilterConflict]:

        conflicts: list[FilterConflict] = []

        # Detect incompatible currencies
        currency_conflict = (
            extracted.currency is not None
            and explicit.currency != extracted.currency
        )

        if currency_conflict:
            conflicts.append("currency")

        # Compare prices only in a known matching currency
        if extracted.currency == explicit.currency:
            minimums = [
                value
                for value in [
                    explicit.min_price,
                    extracted.min_price,
                ]
                if value is not None
            ]

            maximums = [
                value
                for value in [
                    explicit.max_price,
                    extracted.max_price,
                ]
                if value is not None
            ]

            if (
                minimums
                and maximums
                and max(minimums) > min(maximums)
            ):
                conflicts.append("price_range")

        # Detect incompatible brand names
        if explicit.brand and extracted.brand:
            explicit_brand = explicit.brand.strip().casefold()
            extracted_brand = extracted.brand.strip().casefold()

            if explicit_brand != extracted_brand:
                conflicts.append("brand")

        return conflicts