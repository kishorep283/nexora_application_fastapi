from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.infrastructure.database import SessionLocal
from app.modules.catalog import Product
from app.modules.inventory import Inventory


def test_create_inventory():
    with SessionLocal() as db:
        product = Product(
            sku="NEX-INV-001",
            name="Inventory Test Product",
            price=Decimal("999.00"),
        )

        db.add(product)
        db.flush()

        inventory = Inventory(product_id=product.id)

        db.add(inventory)
        db.commit()
        db.refresh(inventory)

        assert inventory.id is not None
        assert inventory.available_quantity == 0
        assert inventory.reserved_quantity == 0
        assert inventory.reorder_level == 10

        db.delete(inventory)
        db.flush()
        db.delete(product)
        db.commit()


def test_duplicate_product_inventory_rejected():
    with SessionLocal() as db:
        product = Product(
            sku="NEX-INV-002",
            name="Duplicate Inventory Test",
            price=Decimal("500.00"),
        )

        db.add(product)
        db.flush()

        first = Inventory(product_id=product.id)
        db.add(first)
        db.commit()

        second = Inventory(product_id=product.id)
        db.add(second)

        with pytest.raises(IntegrityError):
            db.commit()

        db.rollback()

        db.delete(first)
        db.flush()
        db.delete(product)
        db.commit()