from pathlib import Path

from infra.db.base import Base
from infra.db import models
from infra.libs.logger import get_logger  # noqa: F401

logger = get_logger("test.db_schema")


def test_schema_has_expected_tables():
    table_names = set(Base.metadata.tables.keys())
    assert table_names == {
        "prices",
        "news",
        "sentiments",
        "daily_newspapers",
        "simulation_runs",
        "calibration_runs",
        "vector_databases",
    }


def test_daily_newspapers_is_a_per_day_input_table():
    """Composite (symbol, date) PK — the OPPOSITE of the append-only run logs.

    The newspaper is input data like prices/news/sentiments: re-creating a day's
    paper overwrites it. If this ever grows a UUID PK, someone has confused it
    with the verdict logs.
    """
    papers = Base.metadata.tables["daily_newspapers"]
    assert [c.name for c in papers.primary_key] == ["symbol", "date"]


def test_daily_newspapers_migration_exists():
    migration = Path("alembic/versions/20260801_0005_add_daily_newspapers.py")
    assert migration.exists()
    content = migration.read_text(encoding="utf-8")
    assert "op.create_table(" in content
    assert '"daily_newspapers"' in content
    assert 'down_revision = "20260725_0004"' in content


def test_simulation_runs_is_an_append_only_log():
    """Per-run UUID PK and a NON-UNIQUE (symbol, date) index.

    A composite (symbol, simulation_date) key would let a re-run overwrite an earlier
    verdict, which is exactly what a credible track record cannot allow. If this test
    ever fails, the append-only guarantee has been traded away.
    """
    runs = Base.metadata.tables["simulation_runs"]
    assert [c.name for c in runs.primary_key] == ["run_id"]

    index = next(i for i in runs.indexes if i.name == "ix_simulation_runs_symbol_date")
    assert index.unique is False
    assert [c.name for c in index.columns] == ["symbol", "simulation_date"]


def test_simulation_runs_keeps_nullable_statistics_nullable():
    """Unmeasured herding must be storable as NULL, never coerced to 0.0."""
    runs = Base.metadata.tables["simulation_runs"]
    for name in ("herding_intensity", "herding_direction", "capital_weighted_herding"):
        assert runs.columns[name].nullable, f"{name} must stay nullable"


def test_calibration_runs_is_an_append_only_log():
    """Per-run UUID PK and a NON-UNIQUE (symbol, date) index.

    Same guarantee as `simulation_runs`: a composite key would let a re-calibration
    overwrite an earlier MET/NOT-MET verdict, and a rewritable verdict history
    proves nothing.
    """
    runs = Base.metadata.tables["calibration_runs"]
    assert [c.name for c in runs.primary_key] == ["run_id"]

    index = next(i for i in runs.indexes if i.name == "ix_calibration_runs_symbol_date")
    assert index.unique is False
    assert [c.name for c in index.columns] == ["symbol", "calibration_date"]


def test_calibration_runs_migration_exists():
    migration = Path("alembic/versions/20260725_0004_add_calibration_runs.py")
    assert migration.exists()
    content = migration.read_text(encoding="utf-8")
    assert "op.create_table(" in content
    assert '"calibration_runs"' in content
    assert 'down_revision = "20260719_0003"' in content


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
