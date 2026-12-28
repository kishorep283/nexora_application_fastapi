import json
import logging

from app.observability.logging import JsonFormatter, log_event
import logging

from app.observability.logging import get_logger, log_event

def test_json_formatter_outputs_structured_log():
    logger = logging.getLogger("nexora.test")
    record = logger.makeRecord(
        name="nexora.test",
        level=logging.INFO,
        fn="test.py",
        lno=10,
        msg="inventory.restocked",
        args=(),
        exc_info=None,
    )

    record.event = "inventory.restocked"
    record.attributes = {
        "product_id": 42,
        "quantity": 50,
    }

    formatter = JsonFormatter()
    result = json.loads(formatter.format(record))

    assert result["level"] == "INFO"
    assert result["event"] == "inventory.restocked"
    assert result["attributes"]["product_id"] == 42
    assert result["attributes"]["quantity"] == 50

def test_json_formatter_includes_exception_details():
    logger = logging.getLogger("nexora.test")

    try:
        raise ValueError("Invalid inventory quantity.")
    except ValueError:
        record = logger.makeRecord(
            name="nexora.test",
            level=logging.ERROR,
            fn="test.py",
            lno=20,
            msg="inventory.operation_failed",
            args=(),
            exc_info=__import__("sys").exc_info(),
        )

    formatter = JsonFormatter()
    result = json.loads(formatter.format(record))

    assert result["level"] == "ERROR"
    assert result["exception"]
    assert "Invalid inventory quantity." in result["exception"]

def test_log_event_emits_structured_attributes(caplog):
    logger = get_logger("nexora.inventory")

    with caplog.at_level(logging.INFO, logger="nexora.inventory"):
        log_event(
            logger,
            logging.INFO,
            "inventory.restocked",
            product_id=42,
            quantity=50,
            available_quantity=120,
            reserved_quantity=10,
            reference_id="PO-1001",
        )

    record = caplog.records[0]

    assert record.event == "inventory.restocked"
    assert record.attributes["product_id"] == 42
    assert record.attributes["quantity"] == 50