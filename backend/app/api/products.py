from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.models.product import (
    Product,
    ProductDetails,
)
from backend.app.storage.product_repository import (
    ProductRepository,
)


router = APIRouter(
    prefix="/v1/products",
    tags=["Products"],
)


@router.get(
    "/{product_id}",
    response_model=ProductDetails,
    responses={
        404: {"description": "Product not found"},
    },
    summary="Retrieve product details",
)
def get_product(
    product_id: UUID,
    repository: Annotated[
        ProductRepository,
        Depends(ProductRepository),
    ],
) -> Product:
    product = repository.get_product(product_id)

    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )

    return product