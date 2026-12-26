
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.catalog import Product


def test_create_product(db_session):
    product = Product(
        sku="NEX-PROD-001",
        name="Test Product",
        description="Product model test",
        price=Decimal("999.00"),
        currency="INR",
    )

    db_session.add(product)
    db_session.flush()
    db_session.refresh(product)

    assert product.id is not None
    assert product.sku == "NEX-PROD-001"
    assert product.name == "Test Product"
    assert product.price == Decimal("999.00")
    assert product.currency == "INR"
    assert product.is_active is True


def test_duplicate_sku_rejected(db_session):
    first = Product(
        sku="NEX-PROD-002",
        name="First Product",
        price=Decimal("500.00"),
    )

    second = Product(
        sku="NEX-PROD-002",
        name="Second Product",
        price=Decimal("700.00"),
    )

    db_session.add(first)
    db_session.flush()

    db_session.add(second)

    with pytest.raises(IntegrityError):
        db_session.flush()


def test_negative_price_rejected(db_session):
    product = Product(
        sku="NEX-PROD-003",
        name="Invalid Price Product",
        price=Decimal("-100.00"),
    )

    db_session.add(product)

    with pytest.raises(IntegrityError):
        db_session.flush()
