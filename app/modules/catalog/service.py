
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.catalog.models import Product
from app.modules.inventory.models import Inventory
from decimal import Decimal

def create_product(
    db: Session,
    *,
    sku: str,
    name: str,
    price: Decimal,
    description: str | None = None,
    currency: str = "INR",
) -> Product:
    product = Product(
        sku=sku,
        name=name,
        description=description,
        price=price,
        currency=currency,
    )

    db.add(product)
    db.flush()

    inventory = Inventory(
        product_id=product.id,
        available_quantity=0,
        reserved_quantity=0,
    )

    db.add(inventory)
    db.flush()

    return product


def get_product(db: Session, product_id: int) -> Product | None:
    return db.scalar(
        select(Product).where(Product.id == product_id)
    )


def list_products(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
) -> list[Product]:
    statement = (
        select(Product)
        .order_by(Product.id.asc())
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


def update_product(
    db: Session,
    product: Product,
    update_data: dict,
) -> Product:
    for field, value in update_data.items():
        setattr(product, field, value)

    db.flush()

    return product
