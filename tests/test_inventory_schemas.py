
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.modules.inventory.schemas import InventoryResponse, RestockRequest


def test_restock_request_valid():
    request = RestockRequest(
        quantity=50,
        reference_id="PO-001",
    )

    assert request.quantity == 50
    assert request.reference_id == "PO-001"


@pytest.mark.parametrize("quantity", [0, -1, -50])
def test_restock_request_invalid_quantity(quantity):
    with pytest.raises(ValidationError):
        RestockRequest(quantity=quantity)


def test_restock_request_reference_optional():
    request = RestockRequest(quantity=10)

    assert request.quantity == 10
    assert request.reference_id is None


def test_restock_request_reference_max_length():
    with pytest.raises(ValidationError):
        RestockRequest(
            quantity=10,
            reference_id="X" * 101,
        )


def test_inventory_response_from_attributes():
    class InventoryObject:
        id = 1
        product_id = 10
        available_quantity = 100
        reserved_quantity = 20
        reorder_level = 10
        updated_at = datetime.now(timezone.utc)

    response = InventoryResponse.model_validate(InventoryObject())

    assert response.id == 1
    assert response.product_id == 10
    assert response.available_quantity == 100
    assert response.reserved_quantity == 20
    assert response.reorder_level == 10
