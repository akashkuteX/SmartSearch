import logging

from fastapi import APIRouter, Depends, HTTPException

from backend.app.api.dependencies import (
    get_interaction_producer,
)
from backend.app.events.interaction_producer import (
    InteractionEventProducer,
)
from backend.app.models.interaction import (
    InteractionEvent,
    InteractionRequest,
    InteractionResponse,
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/v1",
    tags=["Interactions"],
)


@router.post(
    "/interactions",
    response_model=InteractionResponse,
    status_code=202,
)
def record_interaction(
    request: InteractionRequest,
    producer: InteractionEventProducer | None = Depends(
        get_interaction_producer
    ),
) -> InteractionResponse:

    if producer is None:
        raise HTTPException(
            status_code=503,
            detail="Interaction service unavailable",
        )

    # Generate server-controlled event metadata
    event = InteractionEvent(
        event_id=request.event_id,
        user_id=request.user_id,
        product_id=request.product_id,
        event_type=request.event_type,
    )

    try:
        accepted = producer.publish(event)

    except Exception:
        logger.exception("Interaction publishing failed")
        accepted = False

    if not accepted:
        raise HTTPException(
            status_code=503,
            detail="Unable to accept interaction",
        )

    return InteractionResponse(
        event_id=event.event_id,
    )