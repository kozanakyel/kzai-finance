from pathlib import Path

from infra.db.base import Base
from infra.db import models
from infra.libs.logger import get_logger  # noqa: F401

logger = get_logger("test.db_schema")


def test_schema_has_expected_tables():
    table_names = set(Base.metadata.tables.keys())
    assert table_names == {"prices", "news", "sentiments", "vector_databases"}


def test_prices_table_columns():
    prices = Base.metadata.tables["prices"]
    expected_columns = {
        "symbol",
        "date",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "buy_volume",
        "sell_volume",
        "price_change_pct",
        "volatility",
        "buy_sell_ratio",
    }
    assert set(prices.columns.keys()) == expected_columns
    logger.info("Prices table columns: %s", set(prices.columns.keys()))


def test_alembic_initial_migration_exists():
    migration = Path("alembic/versions/20260209_0001_initial_schema.py")
    assert migration.exists()
    content = migration.read_text(encoding="utf-8")
    assert "op.create_table(" in content
    assert '"prices"' in content
    assert '"news"' in content
    assert '"sentiments"' in content
