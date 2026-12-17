import json
import logging
import os
import tempfile

from pathlib import Path

from backend.app.models.analytics import HotQuery


logger = logging.getLogger(__name__)

DEFAULT_MANIFEST_PATH = Path("data/hot_queries.json")


class HotQueryManifest:

    def __init__(self, path=DEFAULT_MANIFEST_PATH):
        self.path = Path(path)

    def save(self, queries: list[HotQuery]) -> None:
        self.path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        payload = [
            query.model_dump(mode="json")
            for query in queries
        ]

        temp_path = None

        try:
            # Write atomically to avoid partial reads
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                delete=False,
            ) as file:
                temp_path = Path(file.name)
                json.dump(payload, file, indent=2)

            os.replace(temp_path, self.path)

        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def load(self) -> list[HotQuery]:

        if not self.path.exists():
            return []

        try:
            payload = json.loads(
                self.path.read_text(encoding="utf-8")
            )

            if not isinstance(payload, list):
                raise ValueError("Invalid manifest format")

            return [
                HotQuery.model_validate(item)
                for item in payload
            ]

        except (OSError, ValueError):
            logger.warning(
                "Unable to load hot-query manifest"
            )

            return []