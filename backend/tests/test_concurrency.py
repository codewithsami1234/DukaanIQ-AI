import threading
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.dialects.postgresql import dialect as postgres_dialect
from sqlalchemy.orm import sessionmaker

from app.core.dates import today
from app.core.errors import AppError
from app.db.base import Base
from app.db.session import install_sqlite_locking
from app.models.entities import AISuggestion, CreditEntry, Customer, Product, Shop, StockMovement, Transaction, User
from app.schemas.dto import ItemIn, TransactionIn
from app.services.accounting import apply_product_delta, outstanding_paisa
from app.services.ledger import create_transaction


def _engine(path: Path):
    engine = create_engine("sqlite:///" + path.resolve().as_posix(), connect_args={"check_same_thread": False})
    install_sqlite_locking(engine)
    Base.metadata.create_all(engine)
    return engine


def test_concurrent_stock_updates_cannot_go_negative(tmp_path):
    engine = _engine(tmp_path / "stock.db")
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    db = Session()
    user = User(email="stock-race@example.com", password_hash="x")
    db.add(user)
    db.flush()
    shop = Shop(user_id=user.id, name="Race", owner_name="R", phone="03001234567", category="Grocery", currency="PKR")
    db.add(shop)
    db.flush()
    product = Product(
        shop_id=shop.id,
        name="Cheeni",
        category="Grocery",
        unit="kg",
        stock_millis=1000,
        purchase_price_paisa=10000,
        inventory_cost_paisa=10000,
        selling_price_paisa=15000,
        low_stock_millis=0,
    )
    db.add(product)
    db.commit()
    product_id = product.id
    db.close()

    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def sell() -> None:
        barrier.wait(timeout=10)
        session = Session()
        try:
            row = session.get(Product, product_id)
            if apply_product_delta(session, row, -1000, -10000):
                session.commit()
                outcomes.append("sold")
            else:
                session.rollback()
                outcomes.append("rejected")
        finally:
            session.close()

    threads = [threading.Thread(target=sell), threading.Thread(target=sell)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    check = Session()
    saved = check.get(Product, product_id)
    assert sorted(outcomes) == ["rejected", "sold"]
    assert saved.stock_millis == 0
    assert saved.inventory_cost_paisa == 0
    check.close()


def test_concurrent_repayments_cannot_exceed_outstanding(tmp_path):
    engine = _engine(tmp_path / "credit.db")
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    db = Session()
    user = User(email="credit-race@example.com", password_hash="x")
    db.add(user)
    db.flush()
    shop = Shop(user_id=user.id, name="Credit", owner_name="R", phone="03001234567", category="Grocery", currency="PKR")
    db.add(shop)
    db.flush()
    customer = Customer(shop_id=shop.id, name="Ali", phone="03001112233", notes="")
    db.add(customer)
    db.commit()
    shop_id = shop.id
    customer_id = customer.id
    db.close()

    starter = Session()
    create_transaction(
        starter,
        starter.get(Shop, shop_id),
        TransactionIn(type="credit", customer_id=customer_id, occurred_on=today(), amount_paisa=10000, description="Udhaar"),
    )
    starter.close()

    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def repay() -> None:
        barrier.wait(timeout=10)
        session = Session()
        try:
            shop_row = session.get(Shop, shop_id)
            create_transaction(
                session,
                shop_row,
                TransactionIn(
                    type="repayment",
                    customer_id=customer_id,
                    occurred_on=today(),
                    amount_paisa=10000,
                    description="Repay",
                ),
            )
            outcomes.append("accepted")
        except AppError:
            session.rollback()
            outcomes.append("rejected")
        finally:
            session.close()

    threads = [threading.Thread(target=repay), threading.Thread(target=repay)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    check = Session()
    assert sorted(outcomes) == ["accepted", "rejected"]
    assert outstanding_paisa(check, shop_id, customer_id) == 0
    check.close()


def test_concurrent_confirms_of_one_suggestion_post_once(tmp_path):
    engine = _engine(tmp_path / "suggestion.db")
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    db = Session()
    user = User(email="suggestion-race@example.com", password_hash="x")
    db.add(user)
    db.flush()
    shop = Shop(user_id=user.id, name="Suggest", owner_name="R", phone="03001234567", category="Grocery", currency="PKR")
    db.add(shop)
    db.flush()
    customer = Customer(shop_id=shop.id, name="Ali", phone="03001112233", notes="")
    product = Product(
        shop_id=shop.id,
        name="Cheeni",
        category="Grocery",
        unit="kg",
        stock_millis=10000,
        purchase_price_paisa=10000,
        inventory_cost_paisa=100000,
        selling_price_paisa=15000,
        low_stock_millis=0,
    )
    db.add(customer)
    db.add(product)
    db.flush()
    suggestion = AISuggestion(
        shop_id=shop.id,
        raw_text="Ali ne 1 kg cheeni udhaar li",
        parsed_json="{}",
        status="pending",
    )
    db.add(suggestion)
    db.commit()
    shop_id = shop.id
    customer_id = customer.id
    product_id = product.id
    suggestion_id = suggestion.id
    db.close()

    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def confirm() -> None:
        barrier.wait(timeout=10)
        session = Session()
        try:
            shop_row = session.get(Shop, shop_id)
            create_transaction(
                session,
                shop_row,
                TransactionIn(
                    type="credit",
                    customer_id=customer_id,
                    occurred_on=today(),
                    description="Udhaar sale",
                    suggestion_id=suggestion_id,
                    items=[
                        ItemIn(
                            product_id=product_id,
                            product_name="Cheeni",
                            unit="kg",
                            quantity_millis=1000,
                            line_total_paisa=15000,
                        )
                    ],
                ),
            )
            outcomes.append("accepted")
        except AppError:
            session.rollback()
            outcomes.append("rejected")
        finally:
            session.close()

    threads = [threading.Thread(target=confirm), threading.Thread(target=confirm)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    check = Session()
    saved = check.get(Product, product_id)
    suggestion_row = check.get(AISuggestion, suggestion_id)
    transactions = check.query(Transaction).filter(Transaction.shop_id == shop_id).all()
    credits = check.query(CreditEntry).filter(CreditEntry.shop_id == shop_id, CreditEntry.voided.is_(False)).all()
    movements = check.query(StockMovement).filter(StockMovement.product_id == product_id).all()
    assert sorted(outcomes) == ["accepted", "rejected"]
    assert len(transactions) == 1
    assert transactions[0].total_paisa == 15000
    assert suggestion_row.status == "confirmed"
    assert suggestion_row.transaction_id == transactions[0].id
    assert len(credits) == 1
    assert credits[0].amount_paisa == 15000
    assert credits[0].transaction_id == transactions[0].id
    assert outstanding_paisa(check, shop_id, customer_id) == 15000
    assert saved.stock_millis == 9000
    assert saved.inventory_cost_paisa == 90000
    assert len(movements) == 1
    assert movements[0].delta_millis == -1000
    assert movements[0].cost_delta_paisa == -10000
    check.close()


def test_postgresql_lock_compiles_without_a_database():
    statement = select(Product).where(Product.id == 1, Product.shop_id == 1).with_for_update()
    sql = str(statement.compile(dialect=postgres_dialect(), compile_kwargs={"literal_binds": True}))
    assert "FOR UPDATE" in sql
