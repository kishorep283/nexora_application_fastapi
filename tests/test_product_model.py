
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.infrastructure.database import SessionLocal
from app.modules.catalog import Product


def test_create_product():
    with SessionLocal() as db:
        product = Product(
            sku="NEX-TEST-001",
            name="Test Product",
            price=Decimal("499.99"),
        )

        db.add(product)
        db.commit()
        db.refresh(product)

        assert product.id is not None
        assert product.sku == "NEX-TEST-001"
        assert product.price == Decimal("499.99")
        assert product.currency == "INR"
        assert product.is_active is True

        db.delete(product)
        db.commit()


def test_duplicate_sku_rejected():
    with SessionLocal() as db:
        first = Product(
            sku="NEX-DUP-001",
            name="Product One",
            price=Decimal("100.00"),
        )
        db.add(first)
        db.commit()

        second = Product(
            sku="NEX-DUP-001",
            name="Product Two",
            price=Decimal("200.00"),
        )
        db.add(second)

        with pytest.raises(IntegrityError):
            db.commit()

        db.rollback()
        db.delete(first)
        db.commit()


def test_negative_price_rejected():
    with SessionLocal() as db:
        product = Product(
            sku="NEX-NEG-001",
            name="Invalid Product",
            price=Decimal("-10.00"),
        )

        db.add(product)

        with pytest.raises(IntegrityError):
            db.commit()

        db.rollback()

        result = db.execute(
            select(Product).where(Product.sku == "NEX-NEG-001")
        )
        assert result.scalar_one_or_none() is None
