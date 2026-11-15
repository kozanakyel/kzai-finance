"""The domain map, enforced: which folder of ``app/`` may import which.

Import statements at module level count; a function-level import is how an entry default
reaches a service (``PriceAgent`` builds a ``DataStore`` only when none was passed).
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[2] / "app"

# Each folder lists the first-party packages it may import, besides itself.
ALLOWED: dict[str, tuple[str, ...]] = {
    "shared": (),
    "finance": (),
    "market": ("app.shared", "app.config", "app.infra.llm", "app.infra.services"),
    "people": (
        "app.shared", "app.config", "app.finance", "app.infra.llm", "app.infra.services",
        "app.market.analytics", "app.market.assets", "app.market.models",
    ),
    "society": ("app.shared", "app.config", "app.people", "app.infra.services"),
    "crowd": (
        "app.shared", "app.config", "app.finance", "app.people", "app.society", "app.infra.llm", "app.infra.services",
        "app.market.analytics", "app.market.assets", "app.market.calendar", "app.market.load_day",
        "app.market.market_day", "app.market.models", "app.market.ports",
    ),
    "evaluation": ("app.shared", "app.config", "app.finance", "app.people", "app.society", "app.crowd", "app.market.models"),
    "anchors": ("app.shared", "app.crowd.models", "app.infra.services"),
}

# Pure code: no language model, no database, no network, not even the logger's handlers.
PURE = (
    "finance",
    "society/models.py", "society/attention.py", "society/messages.py", "society/aggregate.py", "society/seeds.py",
    "society/patterns.py", "society/network.py", "society/memory.py",
    "market/assets.py", "market/market_day.py", "market/calendar.py", "market/models.py", "market/analytics",
    "people/models.py", "people/memory.py", "people/experience.py", "people/life.py",
    "crowd/models.py", "crowd/spec.py", "crowd/wallets.py", "crowd/attention.py",
    "anchors/models.py", "anchors/hashing.py",
)
FORBIDDEN_IN_PURE = ("app.infra", "app.config", "openai", "anthropic", "httpx", "sqlalchemy", "langsmith", "langfuse", "asyncpg")


def top_level_imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.append(node.module)
            found.extend(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def modules_of(domain: str) -> list[Path]:
    return sorted((APP / domain).rglob("*.py"))


@pytest.mark.parametrize("domain", sorted(ALLOWED))
def test_a_domain_imports_only_what_the_map_allows(domain: str) -> None:
    own = f"app.{domain}"
    allowed = (own, *ALLOWED[domain])
    bad = []
    for path in modules_of(domain):
        for name in top_level_imports(path):
            if not name.startswith("app."):
                continue
            if not any(name == a or name.startswith(a + ".") or a.startswith(name + ".") for a in allowed):
                bad.append(f"{path.relative_to(APP)} imports {name}")
    assert not bad, "\n".join(sorted(set(bad)))


def test_pure_modules_touch_no_service() -> None:
    bad = []
    for entry in PURE:
        target = APP / entry
        paths = sorted(target.rglob("*.py")) if target.is_dir() else [target]
        for path in paths:
            for name in top_level_imports(path):
                if any(name == f or name.startswith(f + ".") for f in FORBIDDEN_IN_PURE):
                    bad.append(f"{path.relative_to(APP)} imports {name}")
    assert not bad, "\n".join(sorted(set(bad)))


def test_finance_never_names_a_person_or_a_coin() -> None:
    words = ("Persona", "Person", "persona_code", "BTC", "bitcoin")
    bad = []
    for path in modules_of("finance"):
        text = path.read_text(encoding="utf-8")
        bad.extend(f"{path.relative_to(APP)}: {w}" for w in words if w in text)
    assert not bad, "\n".join(bad)


def test_no_folder_is_only_a_cache() -> None:
    """A folder without a real file would be noise in the tree."""
    empty = [
        str(d.relative_to(APP)) for d in APP.rglob("*")
        if d.is_dir() and d.name != "__pycache__" and "__pycache__" not in d.parts
        and not any(f.is_file() and "__pycache__" not in f.parts for f in d.rglob("*"))
    ]
    assert not empty, empty
