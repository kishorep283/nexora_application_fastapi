
from decimal import Decimal

from sqlalchemy import select

from app.modules.catalog.models import Product
from app.modules.catalog.service import (
    create_product,
    get_product,
    list_products,
    update_product,
)
from app.modules.inventory.models import Inventory

import pytest

from app.modules.catalog.service import create_product
from app.modules.catalog.models import Product


def create_test_product(db_session, sku="TEST-SKU-001"):
    return create_product(
        db_session,
        sku=sku,
        name="Test Product",
        price=Decimal("499.00"),
    )


def test_create_product_creates_inventory(db_session):
    product = create_test_product(db_session)

    inventory = db_session.scalar(
        select(Inventory).where(
            Inventory.product_id == product.id
        )
    )

    assert product.id is not None
    assert product.sku == "TEST-SKU-001"

    assert inventory is not None
    assert inventory.available_quantity == 0
    assert inventory.reserved_quantity == 0


def test_get_product_success(db_session):
    product = create_test_product(db_session)

    result = get_product(db_session, product.id)

    assert result is not None
    assert result.id == product.id
    assert result.sku == product.sku


def test_get_product_not_found(db_session):
    result = get_product(db_session, 999999)

    assert result is None


def test_list_products(db_session):
    first = create_test_product(db_session, "TEST-SKU-001")
    second = create_test_product(db_session, "TEST-SKU-002")
    third = create_test_product(db_session, "TEST-SKU-003")

    result = list_products(db_session)

    result_ids = [product.id for product in result]

    assert first.id in result_ids
    assert second.id in result_ids
    assert third.id in result_ids


def test_list_products_pagination(db_session):
    create_test_product(db_session, "TEST-SKU-001")
    create_test_product(db_session, "TEST-SKU-002")
    create_test_product(db_session, "TEST-SKU-003")

    result = list_products(db_session, skip=1, limit=1)

    assert len(result) == 1


def test_update_product(db_session):
    product = create_test_product(db_session)

    updated_product = update_product(
        db_session,
        product,
        {
            "name": "Updated Product",
            "price": Decimal("799.00"),
        },
    )

    assert updated_product.name == "Updated Product"
    assert updated_product.price == Decimal("799.00")
    assert updated_product.sku == "TEST-SKU-001"


def test_product_creation_failure_can_be_rolled_back(
    db_session,
    monkeypatch,
):
    from app.modules.catalog.models import Product
    from app.modules.catalog.service import create_product

    original_flush = db_session.flush
    flush_count = 0

    def controlled_flush(*args, **kwargs):
        nonlocal flush_count
        flush_count += 1

        # First flush persists the product.
        # Second flush simulates inventory persistence failure.
        if flush_count == 2:
            raise RuntimeError(
                "Simulated inventory creation failure"
            )

        return original_flush(*args, **kwargs)

    monkeypatch.setattr(db_session, "flush", controlled_flush)

    with pytest.raises(RuntimeError):
        with db_session.begin_nested():
            create_product(
                db_session,
                sku="ROLLBACK-TEST-001",
                name="Rollback Test Product",
                price=Decimal("499.00"),
            )

    product = db_session.scalar(
        select(Product).where(
            Product.sku == "ROLLBACK-TEST-001"
        )
    )

    assert product is None
