from datetime import datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.app.models.interaction import (
    InteractionEvent,
    InteractionType,
)


def make_event(**kwargs):
    data = {
        "user_id": "user-101",
        "product_id": uuid4(),
        "event_type": "click",
    }

    data.update(kwargs)

    return InteractionEvent(**data)


@pytest.mark.parametrize(
    "event_type,weight",
    [
        ("impression", 0.1),
        ("click", 1.0),
        ("wishlist", 2.0),
        ("add_to_cart", 3.0),
        ("purchase", 5.0),
    ],
)
def test_interaction_weights(event_type, weight):
    event = make_event(event_type=event_type)

    assert event.weight == weight


def test_unique_event_ids():
    assert make_event().event_id != make_event().event_id


def test_default_schema_version():
    assert make_event().schema_version == 1


def test_timezone_aware_timestamp():
    assert make_event().occurred_at.utcoffset() is not None


def test_user_id_normalization():
    event = make_event(user_id="  user-101  ")

    assert event.user_id == "user-101"


@pytest.mark.parametrize("user_id", ["", "   ", "x" * 129])
def test_invalid_user_id(user_id):
    with pytest.raises(ValidationError):
        make_event(user_id=user_id)


def test_invalid_product_id():
    with pytest.raises(ValidationError):
        make_event(product_id="invalid")


def test_invalid_event_type():
    with pytest.raises(ValidationError):
        make_event(event_type="unknown")


def test_invalid_schema_version():
    with pytest.raises(ValidationError):
        make_event(schema_version=2)


def test_naive_timestamp_rejected():
    with pytest.raises(ValidationError):
        make_event(occurred_at=datetime.now())


def test_client_cannot_override_weight():
    with pytest.raises(ValidationError):
        make_event(weight=1000)


def test_serialization_roundtrip():
    event = make_event()

    restored = InteractionEvent.model_validate_json(
        event.model_dump_json()
    )

    assert restored == event
    assert restored.event_type == InteractionType.CLICK