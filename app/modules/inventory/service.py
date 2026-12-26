from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.inventory.models import Inventory, InventoryMovement
from app.modules.inventory.enums import InventoryMovementType

def reserve_stock(
    db: Session,
    product_id: int,
    quantity: int,
    reference_id: str | None = None,
) -> Inventory:

    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    statement = (
        select(Inventory)
        .where(Inventory.product_id == product_id)
        .with_for_update()
    )

    stock = db.scalar(statement)

    if stock is None:
        raise LookupError("Inventory record not found.")

    if stock.available_quantity < quantity:
        raise ValueError("Insufficient stock available.")

    # Stop here for now.
    available_delta = -quantity
    reserved_delta = quantity
    stock.available_quantity += available_delta
    stock.reserved_quantity += reserved_delta
    movement = InventoryMovement(
        product_id=product_id,
        movement_type=InventoryMovementType.RESERVATION.value,
        available_delta=available_delta,
        reserved_delta=reserved_delta,
        reference_type="Order",
        reference_id=reference_id,
        reason="Stock reserved for order.",
    )
    db.add(movement)
    return stock