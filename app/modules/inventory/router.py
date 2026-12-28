
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.infrastructure.database import get_db
from app.modules.inventory.models import Inventory
from app.modules.inventory.schemas import InventoryResponse, RestockRequest
from app.modules.inventory.service import (
    get_low_stock_inventory,
    restock_stock,
)

router = APIRouter(
    prefix="/inventory",
    tags=["Inventory"],
)

# IMPORTANT: Keep this route above /{product_id}
@router.get(
    "/low-stock",
    response_model=list[InventoryResponse],
    status_code=status.HTTP_200_OK,
)
def get_low_stock(
    db: Session = Depends(get_db),
):
    return get_low_stock_inventory(db)

@router.get(
    "/{product_id}",
    response_model=InventoryResponse,
    status_code=status.HTTP_200_OK,
)
def get_inventory(
    product_id: int,
    db: Session = Depends(get_db),
):
    stock = db.scalar(
        select(Inventory).where(
            Inventory.product_id == product_id
        )
    )

    if stock is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inventory record not found.",
        )

    return stock

@router.post(
    "/{product_id}/restock",
    response_model=InventoryResponse,
    status_code=status.HTTP_200_OK,
)
def restock_inventory(
    product_id: int,
    request: RestockRequest,
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            stock = restock_stock(
                db=db,
                product_id=product_id,
                quantity=request.quantity,
                reference_id=request.reference_id,
            )

        return stock

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to restock inventory.",
        ) from exc