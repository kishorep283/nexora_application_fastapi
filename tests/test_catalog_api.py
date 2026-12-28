
from decimal import Decimal

from sqlalchemy import select

from app.modules.catalog.models import Product
from app.modules.inventory.models import Inventory
import pytest
from fastapi.testclient import TestClient
from app.modules.catalog.service import (
    create_product,
    get_product,
    list_products,
    update_product,
)

def test_create_product_success(client, db_session):
    response = client.post(
        "/products",
        json={
            "sku": "CAT-API-001",
            "name": "Wireless Headphones",
            "description": "Bluetooth headphones",
            "price": "2499.00",
            "currency": "INR",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["sku"] == "CAT-API-001"
    assert data["name"] == "Wireless Headphones"
    assert Decimal(data["price"]) == Decimal("2499.00")
    assert data["currency"] == "INR"
    assert data["is_active"] is True

    inventory = db_session.scalar(
        select(Inventory).where(
            Inventory.product_id == data["id"]
        )
    )

    assert inventory is not None
    assert inventory.available_quantity == 0
    assert inventory.reserved_quantity == 0


def test_create_product_duplicate_sku(client):
    payload = {
        "sku": "CAT-DUP-001",
        "name": "Duplicate Test Product",
        "price": "499.00",
    }

    first_response = client.post("/products", json=payload)
    second_response = client.post("/products", json=payload)

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_create_product_invalid_price(client):
    response = client.post(
        "/products",
        json={
            "sku": "CAT-INVALID-001",
            "name": "Invalid Product",
            "price": "-100.00",
        },
    )

    assert response.status_code == 422


def test_get_product_success(client):
    create_response = client.post(
        "/products",
        json={
            "sku": "CAT-GET-001",
            "name": "Get Test Product",
            "price": "599.00",
        },
    )

    product_id = create_response.json()["id"]

    response = client.get(f"/products/{product_id}")

    assert response.status_code == 200
    assert response.json()["id"] == product_id
    assert response.json()["sku"] == "CAT-GET-001"


def test_get_product_not_found(client):
    response = client.get("/products/999999")

    assert response.status_code == 404


def test_list_products(client):
    for index in range(3):
        response = client.post(
            "/products",
            json={
                "sku": f"CAT-LIST-{index:03d}",
                "name": f"List Product {index}",
                "price": "299.00",
            },
        )
        assert response.status_code == 201

    response = client.get("/products")

    assert response.status_code == 200
    assert len(response.json()) == 3


def test_list_products_pagination(client):
    for index in range(3):
        client.post(
            "/products",
            json={
                "sku": f"CAT-PAGE-{index:03d}",
                "name": f"Page Product {index}",
                "price": "199.00",
            },
        )

    response = client.get("/products?skip=1&limit=1")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_update_product_partial(client):
    create_response = client.post(
        "/products",
        json={
            "sku": "CAT-UPDATE-001",
            "name": "Original Product",
            "description": "Original description",
            "price": "499.00",
        },
    )

    product_id = create_response.json()["id"]

    response = client.patch(
        f"/products/{product_id}",
        json={
            "name": "Updated Product",
            "price": "799.00",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["name"] == "Updated Product"
    assert Decimal(data["price"]) == Decimal("799.00")

    # Fields not supplied in PATCH must remain unchanged.
    assert data["sku"] == "CAT-UPDATE-001"
    assert data["description"] == "Original description"


def test_update_product_not_found(client):
    response = client.patch(
        "/products/999999",
        json={"name": "Updated Name"},
    )

    assert response.status_code == 404


def test_update_product_empty_payload(client):
    create_response = client.post(
        "/products",
        json={
            "sku": "CAT-EMPTY-001",
            "name": "Empty Update Product",
            "price": "499.00",
        },
    )

    product_id = create_response.json()["id"]

    response = client.patch(
        f"/products/{product_id}",
        json={},
    )

    assert response.status_code == 400

@pytest.mark.parametrize(
    "payload",
    [
        {"name": None},
        {"price": None},
        {"currency": None},
        {"is_active": None},
    ],
)
def test_update_product_rejects_null_non_nullable_fields(
    client,
    db_session,
    payload,
):
    inventory = create_product(
        db_session,
        sku="NULL-TEST-001",
        name="Null Validation Test Product",
        price=Decimal("499.00"),
    )

    response = client.patch(
        f"/products/{inventory.id}",
        json=payload,
    )

    assert response.status_code == 422