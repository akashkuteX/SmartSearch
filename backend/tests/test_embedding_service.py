from unittest.mock import Mock

import numpy as np
import pytest

from backend.app.embeddings.embedding_service import (
    EmbeddingService,
    EMBEDDING_DIMENSION,
    BATCH_SIZE,
)


@pytest.fixture
def embedder():
    model = Mock()

    model.get_sentence_embedding_dimension.return_value = 384

    def encode(texts, **kwargs):
        vectors = np.ones(
            (len(texts), 384),
            dtype=np.float32,
        )

        return vectors / np.linalg.norm(
            vectors,
            axis=1,
            keepdims=True,
        )

    model.encode.side_effect = encode

    return EmbeddingService(model=model, device="cpu")


def test_embedding_dimension(embedder):
    vector = embedder.embed_query("headphones")

    assert len(vector) == EMBEDDING_DIMENSION


def test_batch_embedding(embedder):
    vectors = embedder.embed_batch([
        "headphones",
        "power bank",
        "keyboard",
    ])

    assert len(vectors) == 3
    assert all(len(vector) == 384 for vector in vectors)


def test_normalized_embedding(embedder):
    vector = embedder.embed_query("headphones")

    assert np.linalg.norm(vector) == pytest.approx(
        1.0, abs=1e-6
    )


def test_encoding_configuration(embedder):
    embedder.embed_batch(["headphones"])

    kwargs = embedder.model.encode.call_args.kwargs

    assert kwargs["normalize_embeddings"] is True
    assert kwargs["batch_size"] == BATCH_SIZE


def test_empty_batch(embedder):
    assert embedder.embed_batch([]) == []

    embedder.model.encode.assert_not_called()


def test_empty_query(embedder):
    with pytest.raises(ValueError):
        embedder.embed_query("   ")


def test_invalid_model_dimension():
    model = Mock()

    model.get_sentence_embedding_dimension.return_value = 768

    with pytest.raises(ValueError):
        EmbeddingService(model=model, device="cpu")