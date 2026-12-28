from pathlib import Path

from app.infra.db import models  # noqa: F401  (registers the ORM tables on Base.metadata)
from app.infra.db.base import Base
from app.shared.logger import get_logger  # noqa: F401

logger = get_logger("test.db_schema")


def test_schema_has_expected_tables():
    """The ORM after the 2026-08-15 reset (news, calibration_runs dropped), the ledgered crowd,
    the v3 society (migrations 0019-0023) the anchor chain (0024) and
    the stop views (0030).

    `calibration_runs` still exists in Supabase as a retained append-only log, but no
    ORM model maps it any more — it is scored from its rows, never written.
    """
    table_names = set(Base.metadata.tables.keys())
    assert table_names == {
        "prices",
        "sentiments",
        "daily_newspapers",
        "newspaper_headlines",
        "simulation_runs",
        "personas",
        "crowd_runs",
        "persona_days",
        "crowd_run_audits",
        "persona_tool_calls",
        "persona_relations",
        "persona_stop_views",
        "persona_messages",
        "persona_wakes",
        "society_memories",
        "person_memories",
        "persona_beliefs",
        "anchors",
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


def test_crowd_runs_is_an_append_only_log():
    """Per-run UUID PK and NON-UNIQUE (symbol, date) / (population, date) indexes.

    Same guarantee as `simulation_runs`: a composite key would let a
    re-run overwrite an earlier verdict, and a rewritable verdict history proves
    nothing. A replay of a day sits next to the live run, never on top of it.
    """
    runs = Base.metadata.tables["crowd_runs"]
    assert [c.name for c in runs.primary_key] == ["run_id"]

    by_symbol = next(i for i in runs.indexes if i.name == "ix_crowd_runs_symbol_date")
    assert by_symbol.unique is False
    assert [c.name for c in by_symbol.columns] == ["symbol", "simulation_date"]

    by_population = next(i for i in runs.indexes if i.name == "ix_crowd_runs_population_date")
    assert by_population.unique is False
    assert [c.name for c in by_population.columns] == ["population_id", "simulation_date"]


def test_persona_days_is_append_only_and_keyed_by_run():
    """A persona's current state is its latest `persona_days` row, never an upsert.

    The (population, persona, date) index is NON-UNIQUE for the same reason: a replay
    writes a second row for the day instead of overwriting the live one.
    """
    days = Base.metadata.tables["persona_days"]
    assert [c.name for c in days.primary_key] == ["id"]

    by_persona = next(i for i in days.indexes if i.name == "ix_persona_days_persona_date")
    assert by_persona.unique is False
    assert [c.name for c in by_persona.columns] == [
        "population_id",
        "persona_code",
        "simulation_date",
    ]
    assert any(i.name == "ix_persona_days_run" for i in days.indexes)


def test_personas_are_keyed_per_population():
    """The 36 named personas are an upsertable roster: composite (population, code) PK."""
    personas = Base.metadata.tables["personas"]
    assert [c.name for c in personas.primary_key] == ["population_id", "persona_code"]


def test_crowd_migration_exists():
    migration = Path("alembic/versions/20260917_0009_ledgered_crowd.py")
    assert migration.exists()
    content = migration.read_text(encoding="utf-8")
    for table in ('"personas"', '"crowd_runs"', '"persona_days"'):
        assert table in content
    assert 'down_revision = "20260815_0008"' in content


def test_crowd_run_audits_are_derived_and_keyed_per_run_and_version():
    """Recomputable from stored runs, so (run_id, rule_version) is
    an upsert key. It sits beside the append-only logs instead of adding columns to
    them, so a backfill never rewrites a stored run."""
    audits = Base.metadata.tables["crowd_run_audits"]
    assert [c.name for c in audits.primary_key] == ["run_id", "rule_version"]
    [fk] = list(audits.c.run_id.foreign_keys)
    assert fk.column.table.name == "crowd_runs" and fk.ondelete == "CASCADE"
    assert audits.c.match_share.nullable and audits.c.cash_share.nullable
    migration = Path("alembic/versions/20261004_0010_crowd_run_audits.py")
    content = migration.read_text(encoding="utf-8")
    assert 'down_revision = "20260917_0009"' in content
    assert "ENABLE ROW LEVEL SECURITY" in content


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
        "price_change_pct",
        "volatility",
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
