import hashlib
import json


TEXT_SCHEMA_VERSION = "1"


class ProductTextBuilder:

    @staticmethod
    def normalize(text: str) -> str:
        return " ".join(text.split())

    @classmethod
    def build(cls, product: dict) -> str:
        fields = []

        # Preserve semantic product identity
        for key in ("title", "brand", "category", "description"):
            value = cls.normalize(
                str(product.get(key) or "")
            )

            if not value:
                continue

            if key == "brand" and value.lower() == "unknown":
                continue

            fields.append(f"{key.title()}: {value}")

        return "\n".join(fields)

    @classmethod
    def content_hash(
        cls,
        product: dict,
        model_name: str,
        model_version: str = "1",
    ) -> str:

        # Include embedding configuration in the hash
        payload = {
            "text": cls.build(product),
            "model": model_name,
            "model_version": model_version,
            "schema_version": TEXT_SCHEMA_VERSION,
            "normalized": True,
        }

        serialized = json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
        )

        return hashlib.sha256(
            serialized.encode("utf-8")
        ).hexdigest()