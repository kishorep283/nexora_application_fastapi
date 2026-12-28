
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class InventoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    available_quantity: int
    reserved_quantity: int
    reorder_level: int
    updated_at: datetime


class RestockRequest(BaseModel):
    quantity: int = Field(gt=0)
    reference_id: str | None = Field(default=None, max_length=100)
