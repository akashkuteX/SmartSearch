
import re

from backend.app.models.query_plan import ExpansionCandidate
from backend.app.models.query_understanding import (
    QueryUnderstanding,
)


class ExpansionGuardrails:

    @staticmethod
    def normalize(value: str) -> str:
        return " ".join(
            re.findall(r"\w+", value.casefold())
        )

    def contains(self, text: str, phrase: str) -> bool:
        text = self.normalize(text)
        phrase = self.normalize(phrase)

        return f" {phrase} " in f" {text} "

    def contains_any(
        self, text: str, phrases: tuple[str, ...]
    ) -> bool:
        return any(
            self.contains(text, phrase)
            for phrase in phrases
        )

    def connectivity_conflict(
        self,
        understanding: QueryUnderstanding,
        title: str,
    ) -> bool:

        wireless = self.contains_any(
            title, ("wireless", "bluetooth", "tws")
        )

        wired = self.contains(title, "wired")

        for attribute in understanding.attributes:

            # Only enforce hard connectivity constraints
            if attribute.constraint != "hard":
                continue

            if self.normalize(attribute.name) != "connectivity":
                continue

            value = self.normalize(attribute.value)

            if value in ("wireless", "bluetooth"):
                if wired and not wireless:
                    return True

            if value == "wired":
                if wireless and not wired:
                    return True

        return False

    def device_conflict(
        self, query: str, title: str
    ) -> bool:

        phone_requested = self.contains_any(
            query, ("phone", "smartphone", "mobile phone")
        )

        protection_requested = self.contains_any(
            query, ("protect", "protection", "scratches")
        )

        tablet_product = self.contains_any(
            title, ("tablet", "tab", "ipad", "mi pad")
        )

        phone_product = self.contains_any(
            title, ("phone", "smartphone", "iphone")
        )

        return (
            phone_requested
            and protection_requested
            and tablet_product
            and not phone_product
        )

    def product_role_conflict(
        self, query: str, title: str
    ) -> bool:

        connection_requested = (
            self.contains(query, "connect")
            and self.contains(query, "laptop")
            and self.contains(query, "monitor")
        )

        monitor_product = self.contains_any(
            title, ("monitor", "lcd monitor", "led monitor")
        )

        connection_accessory = self.contains_any(
            title, ("adapter", "converter", "cable", "hub", "dock")
        )

        return (
            connection_requested
            and monitor_product
            and not connection_accessory
        )

    def charging_conflict(
        self, query: str, title: str
    ) -> bool:

        charging_requested = self.contains_any(
            query, ("charge", "charging")
        )

        no_socket = self.contains_any(
            query,
            (
                "without a wall socket",
                "without a socket",
                "without a power outlet",
                "without electricity",
            ),
        )

        if not charging_requested or not no_socket:
            return False

        # Reject accessories that cannot supply power independently
        if self.contains_any(
            title,
            (
                "power bank cable",
                "power bank charging cable",
                "power bank case",
                "organizer bag",
            ),
        ):
            return True

        power_bank = self.contains_any(
            title, ("power bank", "powerbank", "portable battery")
        )

        accessory = self.contains_any(
            title,
            (
                "cable",
                "wall charger",
                "travel adapter",
                "power adapter",
            ),
        )

        return accessory and not power_bank

    def rejection_reasons(
        self,
        understanding: QueryUnderstanding,
        candidate: ExpansionCandidate,
    ) -> list[str]:

        query = understanding.original_query
        title = candidate.title

        reasons = []

        if self.connectivity_conflict(understanding, title):
            reasons.append("connectivity_conflict")

        if self.device_conflict(query, title):
            reasons.append("device_conflict")

        if self.product_role_conflict(query, title):
            reasons.append("product_role_conflict")

        if self.charging_conflict(query, title):
            reasons.append("charging_conflict")

        return reasons

    def validate(
        self,
        understanding: QueryUnderstanding,
        candidates: list[ExpansionCandidate],
    ) -> list[ExpansionCandidate]:

        # Preserve the order of accepted candidates
        return [
            candidate
            for candidate in candidates
            if not self.rejection_reasons(
                understanding, candidate
            )
        ]
