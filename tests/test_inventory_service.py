
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.modules.catalog import Product
from app.modules.inventory import Inventory, InventoryMovement
from app.modules.inventory.enums import InventoryMovementType
from app.modules.inventory.service import reserve_stock


def create_inventory(db_session, available_quantity=20):
    product = Product(
        sku="NEX-RES-001",
        name="Reservation Test Product",
        price=Decimal("999.00"),
    )

    db_session.add(product)
    db_session.flush()

    inventory = Inventory(
        product_id=product.id,
        available_quantity=available_quantity,
        reserved_quantity=0,
    )

    db_session.add(inventory)
    db_session.flush()

    # Finish the setup savepoint before testing the service transaction.
    db_session.commit()

    return product, inventory


def test_reserve_stock_success(db_session):
    product, inventory = create_inventory(db_session)

    with db_session.begin():
        result = reserve_stock(
            db_session,
            product_id=product.id,
            quantity=7,
            reference_id="ORD-001",
        )

    assert result.available_quantity == 13
    assert result.reserved_quantity == 7

    movement = db_session.scalar(
        select(InventoryMovement).where(
            InventoryMovement.product_id == product.id
        )
    )

    assert movement is not None
    assert movement.movement_type == InventoryMovementType.RESERVATION.value
    assert movement.available_delta == -7
    assert movement.reserved_delta == 7
    assert movement.reference_id == "ORD-001"


def test_reserve_stock_insufficient_quantity(db_session):
    product, inventory = create_inventory(db_session, available_quantity=5)

    with pytest.raises(ValueError, match="Insufficient stock"):
        with db_session.begin():
            reserve_stock(
                db_session,
                product_id=product.id,
                quantity=10,
            )

    db_session.refresh(inventory)

    assert inventory.available_quantity == 5
    assert inventory.reserved_quantity == 0

    movements = db_session.scalars(
        select(InventoryMovement).where(
            InventoryMovement.product_id == product.id
        )
    ).all()

    assert len(movements) == 0


@pytest.mark.parametrize("quantity", [0, -1, -10])
def test_reserve_stock_invalid_quantity(db_session, quantity):
    product, inventory = create_inventory(db_session)

    with pytest.raises(ValueError, match="greater than zero"):
        with db_session.begin():
            reserve_stock(
                db_session,
                product_id=product.id,
                quantity=quantity,
            )

    assert inventory.available_quantity == 20
    assert inventory.reserved_quantity == 0


def test_reserve_stock_inventory_not_found(db_session):
    with pytest.raises(LookupError, match="Inventory record not found"):
        with db_session.begin():
            reserve_stock(
                db_session,
                product_id=-1,
                quantity=5,
            )


def test_reserve_stock_transaction_rollback(db_session):
    product, inventory = create_inventory(db_session)

    with pytest.raises(RuntimeError, match="Simulated failure"):
        with db_session.begin():
            reserve_stock(
                db_session,
                product_id=product.id,
                quantity=7,
                reference_id="ORD-ROLLBACK",
            )

            raise RuntimeError("Simulated failure")

    db_session.refresh(inventory)

    assert inventory.available_quantity == 20
    assert inventory.reserved_quantity == 0

    movements = db_session.scalars(
        select(InventoryMovement).where(
            InventoryMovement.product_id == product.id
        )
    ).all()

    assert len(movements) == 0
