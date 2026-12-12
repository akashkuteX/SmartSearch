import torch

from sentence_transformers import SentenceTransformer


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_VERSION = "1"
EMBEDDING_DIMENSION = 384
BATCH_SIZE = 32


class EmbeddingService:

    def __init__(self, model=None, device=None):
        self.device = device or (
            "cuda" if torch.cuda.is_available() else "cpu"
        )

        self.model = (
            model if model is not None
            else SentenceTransformer(
                MODEL_NAME,
                device=self.device,
            )
        )

        self.dimension = (
            self.model.get_sentence_embedding_dimension()
        )

        if self.dimension != EMBEDDING_DIMENSION:
            raise ValueError("Unexpected embedding dimension")

    def embed_batch(
        self,
        texts: list[str],
    ) -> list[list[float]]:

        if not texts:
            return []

        if any(not text.strip() for text in texts):
            raise ValueError("Embedding text cannot be empty")

        # Generate normalized embeddings in batches
        embeddings = self.model.encode(
            texts,
            batch_size=BATCH_SIZE,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )

        return embeddings.tolist()

    def embed_query(self, query: str) -> list[float]:
        return self.embed_batch([query])[0]