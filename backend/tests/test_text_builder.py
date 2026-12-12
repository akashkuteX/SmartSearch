from backend.app.embeddings.text_builder import (
    ProductTextBuilder,
)


def sample_product():
    return {
        "title": "Wireless Headphones",
        "description": "Noise cancelling audio",
        "category": "Headphones",
        "brand": "Sony",
        "price": 1500,
        "stock": 20,
    }


def test_semantic_text():
    text = ProductTextBuilder.build(sample_product())

    assert "Title: Wireless Headphones" in text
    assert "Brand: Sony" in text
    assert "Category: Headphones" in text
    assert "Description: Noise cancelling audio" in text


def test_dynamic_fields_excluded():
    text = ProductTextBuilder.build(sample_product())

    assert "1500" not in text
    assert "Stock:" not in text


def test_unknown_brand_excluded():
    product = sample_product()
    product["brand"] = "Unknown"

    assert "Brand:" not in ProductTextBuilder.build(product)


def test_whitespace_normalization():
    product = sample_product()
    product["title"] = "Wireless   Headphones"

    assert "Wireless Headphones" in ProductTextBuilder.build(
        product
    )


def test_dynamic_update_preserves_hash():
    product = sample_product()

    original = ProductTextBuilder.content_hash(
        product, "model-a"
    )

    product["price"] = 1200
    product["stock"] = 5

    updated = ProductTextBuilder.content_hash(
        product, "model-a"
    )

    assert original == updated


def test_semantic_update_changes_hash():
    product = sample_product()

    original = ProductTextBuilder.content_hash(
        product, "model-a"
    )

    product["description"] = "Waterproof gaming headphones"

    updated = ProductTextBuilder.content_hash(
        product, "model-a"
    )

    assert original != updated


def test_model_change_invalidates_hash():
    product = sample_product()

    assert ProductTextBuilder.content_hash(
        product, "model-a"
    ) != ProductTextBuilder.content_hash(
        product, "model-b"
    )