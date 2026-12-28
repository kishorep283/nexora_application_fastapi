
from app.modules.catalog.models import Product
from app.modules.inventory.models import Inventory
from sqlalchemy import select

from app.modules.inventory.models import InventoryMovement
from app.modules.inventory.service import get_low_stock_inventory

def create_inventory(db_session, quantity=100,sku="API-TEST-001"):
    product = Product(
        sku=sku,
        name="API Test Product",
        price=499.00,
    )

    db_session.add(product)
    db_session.flush()

    inventory = Inventory(
        product_id=product.id,
        available_quantity=quantity,
        reserved_quantity=0,
        reorder_level=10,
    )

    db_session.add(inventory)
    db_session.flush()

    return inventory


def test_get_inventory_success(client, db_session):
    inventory = create_inventory(db_session)

    response = client.get(
        f"/inventory/{inventory.product_id}"
    )

    assert response.status_code == 200
    assert response.json()["product_id"] == inventory.product_id
    assert response.json()["available_quantity"] == 100


def test_get_inventory_not_found(client):
    response = client.get("/inventory/999999")

    assert response.status_code == 404


def test_restock_inventory_success(client, db_session):
    inventory = create_inventory(db_session)
    product_id = inventory.product_id

    # Finish the test-data setup transaction.
    db_session.commit()

    response = client.post(
        f"/inventory/{product_id}/restock",
        json={
            "quantity": 50,
            "reference_id": "PO-API-001",
        },
    )

    assert response.status_code == 200
    assert response.json()["available_quantity"] == 150


def test_restock_inventory_invalid_quantity(client, db_session):
    inventory = create_inventory(db_session)

    response = client.post(
        f"/inventory/{inventory.product_id}/restock",
        json={
            "quantity": 0,
        },
    )

    assert response.status_code == 422

def test_restock_inventory_records_movement(client, db_session):

    inventory = create_inventory(db_session)
    product_id = inventory.product_id

    # Finish the test-data setup transaction.
    db_session.commit()

    response = client.post(
        f"/inventory/{product_id}/restock",
        json={
            "quantity": 30,
            "reference_id": "PO-API-002",
        },
    )

    assert response.status_code == 200
    assert response.json()["available_quantity"] == 130

    # Verify that the inventory movement was recorded
    movement = db_session.scalar(
    select(InventoryMovement).where(
        InventoryMovement.product_id == product_id,
        InventoryMovement.reference_id == "PO-API-002",
        )
    )

    assert movement is not None
    assert movement.movement_type == "RESTOCK"
    assert movement.available_delta == 30
    assert movement.reserved_delta == 0
    assert movement.reference_id == "PO-API-002"
    assert movement.reference_type == "PurchaseOrder"

def test_restock_inventory_not_found(client):
    response = client.post(
        "/inventory/999999/restock",
        json={
            "quantity": 10,
            "reference_id": "PO-API-003",
        },
    )

    assert response.status_code == 404

def test_restock_inventory_negative_quantity(client, db_session):
    inventory = create_inventory(db_session)

    response = client.post(
        f"/inventory/{inventory.product_id}/restock",
        json={
            "quantity": -10,
            "reference_id": "PO-API-004",
        },
    )

    assert response.status_code == 422


def test_get_low_stock_inventory_api(client, db_session):
    low_stock = create_inventory(
        db_session,
        quantity=5,
        sku="API-LOW-001",
    )

    normal_stock = create_inventory(
        db_session,
        quantity=50,
        sku="API-LOW-002",
    )

    low_stock.reorder_level = 10
    normal_stock.reorder_level = 10

    db_session.flush()

    response = client.get("/inventory/low-stock")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["product_id"] == low_stock.product_id
    assert data[0]["available_quantity"] == 5

def test_get_low_stock_inventory_api_sorted(client, db_session):
    first = create_inventory(
        db_session, quantity=8, sku="API-SORT-001"
    )
    second = create_inventory(
        db_session, quantity=3, sku="API-SORT-002"
    )
    third = create_inventory(
        db_session, quantity=5, sku="API-SORT-003"
    )

    first.reorder_level = 10
    second.reorder_level = 10
    third.reorder_level = 10

    db_session.flush()

    response = client.get("/inventory/low-stock")

    assert response.status_code == 200

    data = response.json()

    assert [
        item["available_quantity"] for item in data
    ] == [3, 5, 8]

def test_get_low_stock_inventory_api_empty(client):
    response = client.get("/inventory/low-stock")

    assert response.status_code == 200
    assert response.json() == []