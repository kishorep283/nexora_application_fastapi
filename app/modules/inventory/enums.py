from enum import StrEnum


class InventoryMovementType(StrEnum):
    RESTOCK = "RESTOCK"
    RESERVATION = "RESERVATION"
    SALE = "SALE"
    RELEASE = "RELEASE"
    ADJUSTMENT = "ADJUSTMENT"

