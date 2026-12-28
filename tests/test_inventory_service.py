
from decimal import Decimal

import pytest
from sqlalchemy import select
from uuid import uuid4
from app.modules.catalog import Product
from app.modules.inventory import Inventory, InventoryMovement
from app.modules.inventory.enums import InventoryMovementType
from app.modules.inventory.service import reserve_stock
from app.modules.inventory.service import get_low_stock_inventory

def create_inventory(
    db_session,
    available_quantity=20,
    sku="NEX-RES-001",
):
    product = Product(
        sku=sku,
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


def test_restock_stock_success(db_session):
    from app.modules.inventory.service import restock_stock

    product, inventory = create_inventory(db_session, available_quantity=20)

    with db_session.begin():
        result = restock_stock(
            db_session,
            product_id=product.id,
            quantity=50,
            reference_id="PO-001",
        )

    assert result.available_quantity == 70
    assert result.reserved_quantity == 0

    movement = db_session.scalar(
        select(InventoryMovement).where(
            InventoryMovement.product_id == product.id
        )
    )

    assert movement is not None
    assert movement.movement_type == InventoryMovementType.RESTOCK.value
    assert movement.available_delta == 50
    assert movement.reserved_delta == 0
    assert movement.reference_type == "PurchaseOrder"
    assert movement.reference_id == "PO-001"


@pytest.mark.parametrize("quantity", [0, -1, -50])
def test_restock_stock_invalid_quantity(db_session, quantity):
    from app.modules.inventory.service import restock_stock

    product, inventory = create_inventory(db_session)

    with pytest.raises(ValueError, match="greater than zero"):
        with db_session.begin():
            restock_stock(
                db_session,
                product_id=product.id,
                quantity=quantity,
            )

    assert inventory.available_quantity == 20
    assert inventory.reserved_quantity == 0


def test_restock_stock_inventory_not_found(db_session):
    from app.modules.inventory.service import restock_stock

    with pytest.raises(LookupError, match="Inventory record not found"):
        with db_session.begin():
            restock_stock(
                db_session,
                product_id=-1,
                quantity=10,
            )


def test_restock_stock_transaction_rollback(db_session):
    from app.modules.inventory.service import restock_stock

    product, inventory = create_inventory(db_session)

    with pytest.raises(RuntimeError, match="Simulated failure"):
        with db_session.begin():
            restock_stock(
                db_session,
                product_id=product.id,
                quantity=50,
                reference_id="PO-ROLLBACK",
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


def test_confirm_sale_success(db_session):
    from app.modules.inventory.service import confirm_sale

    product, inventory = create_inventory(db_session, available_quantity=20)

    with db_session.begin():
        reserve_stock(
            db_session,
            product_id=product.id,
            quantity=5,
            reference_id="ORD-SALE-001",
        )

    with db_session.begin():
        result = confirm_sale(
            db_session,
            product_id=product.id,
            quantity=5,
            reference_id="ORD-SALE-001",
        )

    assert result.available_quantity == 15
    assert result.reserved_quantity == 0

    movement = db_session.scalar(
        select(InventoryMovement).where(
            InventoryMovement.product_id == product.id,
            InventoryMovement.movement_type == InventoryMovementType.SALE.value,
        )
    )

    assert movement is not None
    assert movement.available_delta == 0
    assert movement.reserved_delta == -5
    assert movement.reference_type == "Order"
    assert movement.reference_id == "ORD-SALE-001"


def test_confirm_sale_insufficient_reserved_stock(db_session):
    from app.modules.inventory.service import confirm_sale

    product, inventory = create_inventory(db_session)

    with pytest.raises(ValueError, match="Insufficient reserved stock"):
        with db_session.begin():
            confirm_sale(
                db_session,
                product_id=product.id,
                quantity=5,
            )

    assert inventory.available_quantity == 20
    assert inventory.reserved_quantity == 0


@pytest.mark.parametrize("quantity", [0, -1, -10])
def test_confirm_sale_invalid_quantity(db_session, quantity):
    from app.modules.inventory.service import confirm_sale

    product, inventory = create_inventory(db_session)

    with pytest.raises(ValueError, match="greater than zero"):
        with db_session.begin():
            confirm_sale(
                db_session,
                product_id=product.id,
                quantity=quantity,
            )

    assert inventory.available_quantity == 20
    assert inventory.reserved_quantity == 0


def test_confirm_sale_inventory_not_found(db_session):
    from app.modules.inventory.service import confirm_sale

    with pytest.raises(LookupError, match="Inventory record not found"):
        with db_session.begin():
            confirm_sale(
                db_session,
                product_id=-1,
                quantity=5,
            )


def test_confirm_sale_duplicate_reference(db_session):
    from app.modules.inventory.service import confirm_sale

    product, inventory = create_inventory(db_session)

    with db_session.begin():
        reserve_stock(
            db_session,
            product_id=product.id,
            quantity=5,
            reference_id="ORD-DUPLICATE-001",
        )

    with db_session.begin():
        confirm_sale(
            db_session,
            product_id=product.id,
            quantity=5,
            reference_id="ORD-DUPLICATE-001",
        )

    with pytest.raises(ValueError, match="Sale already confirmed"):
        with db_session.begin():
            confirm_sale(
                db_session,
                product_id=product.id,
                quantity=5,
                reference_id="ORD-DUPLICATE-001",
            )

    db_session.refresh(inventory)

    assert inventory.available_quantity == 15
    assert inventory.reserved_quantity == 0


def test_confirm_sale_transaction_rollback(db_session):
    from app.modules.inventory.service import confirm_sale

    product, inventory = create_inventory(db_session)

    with db_session.begin():
        reserve_stock(
            db_session,
            product_id=product.id,
            quantity=5,
            reference_id="ORD-ROLLBACK-001",
        )

    with pytest.raises(RuntimeError, match="Simulated failure"):
        with db_session.begin():
            confirm_sale(
                db_session,
                product_id=product.id,
                quantity=5,
                reference_id="ORD-ROLLBACK-001",
            )

            raise RuntimeError("Simulated failure")

    db_session.refresh(inventory)

    assert inventory.available_quantity == 15
    assert inventory.reserved_quantity == 5

    movements = db_session.scalars(
        select(InventoryMovement).where(
            InventoryMovement.product_id == product.id,
            InventoryMovement.movement_type == InventoryMovementType.SALE.value,
        )
    ).all()

    assert len(movements) == 0


def test_release_reservation_success(db_session):
    from app.modules.inventory.service import release_reservation

    product, inventory = create_inventory(db_session)

    with db_session.begin():
        reserve_stock(
            db_session,
            product_id=product.id,
            quantity=5,
            reference_id="ORD-RELEASE-001",
        )

    with db_session.begin():
        result = release_reservation(
            db_session,
            product_id=product.id,
            quantity=5,
            reference_id="ORD-RELEASE-001",
        )

    assert result.available_quantity == 20
    assert result.reserved_quantity == 0

    movement = db_session.scalar(
        select(InventoryMovement).where(
            InventoryMovement.product_id == product.id,
            InventoryMovement.movement_type == InventoryMovementType.RELEASE.value,
        )
    )

    assert movement is not None
    assert movement.available_delta == 5
    assert movement.reserved_delta == -5
    assert movement.reference_type == "Order"
    assert movement.reference_id == "ORD-RELEASE-001"


def test_release_reservation_insufficient_reserved_stock(db_session):
    from app.modules.inventory.service import release_reservation

    product, inventory = create_inventory(db_session)

    with pytest.raises(ValueError, match="Insufficient reserved stock"):
        with db_session.begin():
            release_reservation(
                db_session,
                product_id=product.id,
                quantity=5,
            )

    assert inventory.available_quantity == 20
    assert inventory.reserved_quantity == 0


@pytest.mark.parametrize("quantity", [0, -1, -10])
def test_release_reservation_invalid_quantity(db_session, quantity):
    from app.modules.inventory.service import release_reservation

    product, inventory = create_inventory(db_session)

    with pytest.raises(ValueError, match="greater than zero"):
        with db_session.begin():
            release_reservation(
                db_session,
                product_id=product.id,
                quantity=quantity,
            )

    assert inventory.available_quantity == 20
    assert inventory.reserved_quantity == 0


def test_release_reservation_inventory_not_found(db_session):
    from app.modules.inventory.service import release_reservation

    with pytest.raises(LookupError, match="Inventory record not found"):
        with db_session.begin():
            release_reservation(
                db_session,
                product_id=-1,
                quantity=5,
            )


def test_release_reservation_duplicate_reference(db_session):
    from app.modules.inventory.service import release_reservation

    product, inventory = create_inventory(db_session)

    with db_session.begin():
        reserve_stock(
            db_session,
            product_id=product.id,
            quantity=5,
            reference_id="ORD-DUPLICATE-RELEASE-001",
        )

    with db_session.begin():
        release_reservation(
            db_session,
            product_id=product.id,
            quantity=5,
            reference_id="ORD-DUPLICATE-RELEASE-001",
        )

    with pytest.raises(ValueError, match="Reservation already released"):
        with db_session.begin():
            release_reservation(
                db_session,
                product_id=product.id,
                quantity=5,
                reference_id="ORD-DUPLICATE-RELEASE-001",
            )

    db_session.refresh(inventory)

    assert inventory.available_quantity == 20
    assert inventory.reserved_quantity == 0


def test_release_reservation_transaction_rollback(db_session):
    from app.modules.inventory.service import release_reservation

    product, inventory = create_inventory(db_session)

    with db_session.begin():
        reserve_stock(
            db_session,
            product_id=product.id,
            quantity=5,
            reference_id="ORD-ROLLBACK-RELEASE-001",
        )

    with pytest.raises(RuntimeError, match="Simulated failure"):
        with db_session.begin():
            release_reservation(
                db_session,
                product_id=product.id,
                quantity=5,
                reference_id="ORD-ROLLBACK-RELEASE-001",
            )

            raise RuntimeError("Simulated failure")

    db_session.refresh(inventory)

    assert inventory.available_quantity == 15
    assert inventory.reserved_quantity == 5

    movements = db_session.scalars(
        select(InventoryMovement).where(
            InventoryMovement.product_id == product.id,
            InventoryMovement.movement_type == InventoryMovementType.RELEASE.value,
        )
    ).all()

    assert len(movements) == 0


def test_get_low_stock_inventory_below_reorder_level(db_session):
    product, inventory = create_inventory(db_session)

    inventory.available_quantity = 5
    inventory.reorder_level = 10
    db_session.flush()
    result = get_low_stock_inventory(db_session)

    assert len(result) == 1
    assert result[0].product_id == product.id



def test_get_low_stock_inventory_at_reorder_level(db_session):
    product, inventory = create_inventory(db_session)

    inventory.available_quantity = 10
    inventory.reorder_level = 10
    db_session.flush()
    result = get_low_stock_inventory(db_session)

    assert len(result) == 1
    assert result[0].product_id == product.id   


def test_get_low_stock_inventory_above_reorder_level(db_session):
    product, inventory = create_inventory(db_session)
    inventory.available_quantity = 20
    inventory.reorder_level = 10

    db_session.flush()
    result = get_low_stock_inventory(db_session)

    assert len(result) == 0

def test_get_low_stock_inventory_sorted_by_available_quantity(db_session):
    _, first = create_inventory(db_session, sku="NEX-LOW-001")
    _, second = create_inventory(db_session, sku="NEX-LOW-002")
    _, third = create_inventory(db_session, sku="NEX-LOW-003")

    first.available_quantity = 8
    second.available_quantity = 3
    third.available_quantity = 5

    first.reorder_level = 10
    second.reorder_level = 10
    third.reorder_level = 10

    db_session.flush()

    result = get_low_stock_inventory(db_session)

    assert [item.available_quantity for item in result] == [3, 5, 8]


def test_get_low_stock_inventory_empty(db_session):
    result = get_low_stock_inventory(db_session)

    assert result == []
