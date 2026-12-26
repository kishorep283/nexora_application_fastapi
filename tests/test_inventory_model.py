
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.catalog import Product
from app.modules.inventory import Inventory


def test_create_inventory(db_session):
    product = Product(
        sku="NEX-INV-001",
        name="Inventory Test Product",
        price=Decimal("999.00"),
    )

    db_session.add(product)
    db_session.flush()

    inventory = Inventory(product_id=product.id)

    db_session.add(inventory)
    db_session.flush()
    db_session.refresh(inventory)

    assert inventory.id is not None
    assert inventory.available_quantity == 0
    assert inventory.reserved_quantity == 0
    assert inventory.reorder_level == 10


def test_duplicate_product_inventory_rejected(db_session):
    product = Product(
        sku="NEX-INV-002",
        name="Duplicate Inventory Test",
        price=Decimal("500.00"),
    )

    db_session.add(product)
    db_session.flush()

    first = Inventory(product_id=product.id)
    db_session.add(first)
    db_session.flush()

    second = Inventory(product_id=product.id)
    db_session.add(second)

    with pytest.raises(IntegrityError):
        db_session.flush()
