
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.inventory.enums import InventoryMovementType
from app.modules.inventory.models import Inventory, InventoryMovement
import logging

from app.observability.logging import get_logger, log_event

logger = get_logger("nexora.inventory")

def _validate_quantity(quantity: int) -> None:
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")


def _get_inventory_for_update(
    db: Session,
    product_id: int,
) -> Inventory:
    statement = (
        select(Inventory)
        .where(Inventory.product_id == product_id)
        .with_for_update()
    )

    stock = db.scalar(statement)

    if stock is None:
        raise LookupError("Inventory record not found.")

    return stock


def _record_movement(
    db: Session,
    product_id: int,
    movement_type: InventoryMovementType,
    available_delta: int,
    reserved_delta: int,
    reference_type: str,
    reference_id: str | None,
    reason: str,
) -> None:
    movement = InventoryMovement(
        product_id=product_id,
        movement_type=movement_type.value,
        available_delta=available_delta,
        reserved_delta=reserved_delta,
        reference_type=reference_type,
        reference_id=reference_id,
        reason=reason,
    )

    db.add(movement)



def restock_stock(
    db: Session,
    product_id: int,
    quantity: int,
    reference_id: str | None = None,
) -> Inventory:

    _validate_quantity(quantity)
    stock = _get_inventory_for_update(db, product_id)

    available_delta = quantity
    reserved_delta = 0

    stock.available_quantity += available_delta

    _record_movement(
        db=db,
        product_id=product_id,
        movement_type=InventoryMovementType.RESTOCK,
        available_delta=available_delta,
        reserved_delta=reserved_delta,
        reference_type="PurchaseOrder",
        reference_id=reference_id,
        reason="Stock replenished.",
    )

    db.flush()
    
    log_event(
        logger,
        logging.INFO,
        "inventory.restocked",
        product_id=product_id,
        quantity=quantity,
        available_quantity=stock.available_quantity,
        reserved_quantity=stock.reserved_quantity,
        reference_id=reference_id,
    )

    return stock
    


def reserve_stock(
    db: Session,
    product_id: int,
    quantity: int,
    reference_id: str | None = None,
) -> Inventory:

    _validate_quantity(quantity)
    stock = _get_inventory_for_update(db, product_id)

    if stock.available_quantity < quantity:
        raise ValueError("Insufficient stock available.")

    available_delta = -quantity
    reserved_delta = quantity

    stock.available_quantity += available_delta
    stock.reserved_quantity += reserved_delta

    _record_movement(
        db=db,
        product_id=product_id,
        movement_type=InventoryMovementType.RESERVATION,
        available_delta=available_delta,
        reserved_delta=reserved_delta,
        reference_type="Order",
        reference_id=reference_id,
        reason="Stock reserved for order.",
    )
    db.flush()

    log_event(
        logger,
        logging.INFO,
        "inventory.reserved",
        product_id=product_id,
        quantity=quantity,
        available_quantity=stock.available_quantity,
        reserved_quantity=stock.reserved_quantity,
        reference_id=reference_id,
    )
    return stock


def confirm_sale(
    db: Session,
    product_id: int,
    quantity: int,
    reference_id: str | None = None,
) -> Inventory:

    _validate_quantity(quantity)
    stock = _get_inventory_for_update(db, product_id)

    if reference_id is not None:
        existing_sale = db.scalar(
            select(InventoryMovement.id).where(
                InventoryMovement.product_id == product_id,
                InventoryMovement.movement_type == InventoryMovementType.SALE.value,
                InventoryMovement.reference_type == "Order",
                InventoryMovement.reference_id == reference_id,
            ).limit(1)
        )

        if existing_sale is not None:
            raise ValueError("Sale already confirmed for this order.")

    if stock.reserved_quantity < quantity:
        raise ValueError("Insufficient reserved stock.")

    available_delta = 0
    reserved_delta = -quantity

    stock.reserved_quantity += reserved_delta

    _record_movement(
        db=db,
        product_id=product_id,
        movement_type=InventoryMovementType.SALE,
        available_delta=available_delta,
        reserved_delta=reserved_delta,
        reference_type="Order",
        reference_id=reference_id,
        reason="Reserved stock consumed after successful payment.",
    )

    return stock


def release_reservation(
    db: Session,
    product_id: int,
    quantity: int,
    reference_id: str | None = None,
) -> Inventory:

    _validate_quantity(quantity)
    stock = _get_inventory_for_update(db, product_id)

    if reference_id is not None:
        existing_release = db.scalar(
            select(InventoryMovement.id).where(
                InventoryMovement.product_id == product_id,
                InventoryMovement.movement_type == InventoryMovementType.RELEASE.value,
                InventoryMovement.reference_type == "Order",
                InventoryMovement.reference_id == reference_id,
            ).limit(1)
        )

        if existing_release is not None:
            raise ValueError("Reservation already released for this order.")

    if stock.reserved_quantity < quantity:
        raise ValueError("Insufficient reserved stock.")

    available_delta = quantity
    reserved_delta = -quantity

    stock.available_quantity += available_delta
    stock.reserved_quantity += reserved_delta

    _record_movement(
        db=db,
        product_id=product_id,
        movement_type=InventoryMovementType.RELEASE,
        available_delta=available_delta,
        reserved_delta=reserved_delta,
        reference_type="Order",
        reference_id=reference_id,
        reason="Reserved stock released after checkout cancellation or payment failure.",
    )

    return stock

def get_low_stock_inventory(
    db: Session,
) -> list[Inventory]:
    statement = (
        select(Inventory)
        .where(
            Inventory.available_quantity <= Inventory.reorder_level
        )
        .order_by(Inventory.available_quantity.asc())
    )

    return list(db.scalars(statement).all())