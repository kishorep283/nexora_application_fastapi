
import threading
import time

from sqlalchemy import select, text

from app.modules.catalog import Product
from app.modules.inventory import Inventory, InventoryMovement
from app.modules.inventory.service import reserve_stock
from tests.conftest import TestingSessionLocal, test_engine


def test_concurrent_reservations_do_not_oversell():
    product_id = None
    worker_results = []
    worker_errors = []

    b_started = threading.Event()

    # Create committed data visible to both independent sessions.
    with TestingSessionLocal() as setup_db:
        product = Product(
            sku="NEX-CONCURRENCY-001",
            name="Concurrency Test Product",
            price=100,
        )

        setup_db.add(product)
        setup_db.flush()

        inventory = Inventory(
            product_id=product.id,
            available_quantity=10,
            reserved_quantity=0,
        )

        setup_db.add(inventory)
        setup_db.commit()

        product_id = product.id

    def transaction_b():
        try:
            with TestingSessionLocal() as db:
                with db.begin():
                    # Identify this connection in PostgreSQL.
                    db.execute(
                        text(
                            "SET application_name = "
                            "'nexora_inventory_worker_b'"
                        )
                    )

                    b_started.set()

                    reserve_stock(
                        db,
                        product_id=product_id,
                        quantity=7,
                        reference_id="ORD-CONCURRENT-B",
                    )

                worker_results.append("reserved")

        except ValueError as exc:
            worker_results.append(str(exc))

        except Exception as exc:
            worker_errors.append(exc)

    session_a = TestingSessionLocal()
    worker = threading.Thread(target=transaction_b)

    try:
        with session_a.begin():
            # Transaction A reserves 7 units and keeps its lock.
            reserve_stock(
                session_a,
                product_id=product_id,
                quantity=7,
                reference_id="ORD-CONCURRENT-A",
            )

            worker.start()

            assert b_started.wait(timeout=5), (
                "Transaction B did not start."
            )

            # Verify B is actually waiting for A's row lock.
            deadline = time.monotonic() + 5
            b_is_blocked = False

            while time.monotonic() < deadline:
                with test_engine.connect() as observer:
                    wait_event = observer.execute(
                        text(
                            """
                            SELECT wait_event_type
                            FROM pg_stat_activity
                            WHERE application_name =
                                'nexora_inventory_worker_b'
                              AND state = 'active'
                            """
                        )
                    ).scalar_one_or_none()

                if wait_event == "Lock":
                    b_is_blocked = True
                    break

                time.sleep(0.05)

            assert b_is_blocked, (
                "Transaction B did not wait for Transaction A's lock."
            )

        # Transaction A has now committed.
        worker.join(timeout=5)

        assert not worker.is_alive(), (
            "Transaction B did not finish."
        )

        assert not worker_errors, worker_errors

        assert worker_results == [
            "Insufficient stock available."
        ]

        # Verify final committed balances.
        with TestingSessionLocal() as verification_db:
            final_inventory = verification_db.scalar(
                select(Inventory).where(
                    Inventory.product_id == product_id
                )
            )

            assert final_inventory.available_quantity == 3
            assert final_inventory.reserved_quantity == 7

            movements = verification_db.scalars(
                select(InventoryMovement).where(
                    InventoryMovement.product_id == product_id
                )
            ).all()

            assert len(movements) == 1
            assert movements[0].reference_id == "ORD-CONCURRENT-A"

    finally:
        if worker.is_alive():
            worker.join(timeout=5)

        session_a.close()

        # Remove committed test data.
        if product_id is not None:
            with TestingSessionLocal() as cleanup_db:
                cleanup_db.query(InventoryMovement).filter_by(
                    product_id=product_id
                ).delete()

                cleanup_db.query(Inventory).filter_by(
                    product_id=product_id
                ).delete()

                cleanup_db.query(Product).filter_by(
                    id=product_id
                ).delete()

                cleanup_db.commit()
