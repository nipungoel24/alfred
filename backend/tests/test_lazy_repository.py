"""Importing backend.app.main must not open a database (ADR-012 finding 7).

The module binds a `repo` that ~120 call sites use. While that binding was a
real `Repository`, importing the module ran `connect()` — creating the file,
applying the schema and running migrations. Two fixtures reload that module,
so `pytest` did all of it to whatever ALFRED_DATABASE_PATH pointed at, and on
2026-11-09 that was the user's real mailbox.

These tests pin the behaviour that makes the import safe, and the lifespan
call that keeps an unopenable database a startup failure rather than a
first-request 500.
"""

import importlib

import pytest
from fastapi.testclient import TestClient

from backend.app.db.repositories import LazyRepository, Repository
from backend.tests import conftest


# ── the proxy itself ──────────────────────────────────────────────────


def test_creating_one_opens_nothing(tmp_path):
    target = tmp_path / "nested" / "mailbox.sqlite3"

    repo = LazyRepository(target)

    assert not repo.is_connected
    assert not target.exists(), "no file"
    assert not target.parent.exists(), "not even the parent directory"


def test_the_first_attribute_access_connects(tmp_path):
    target = tmp_path / "mailbox.sqlite3"
    repo = LazyRepository(target)

    repo.con.execute("SELECT 1").fetchone()

    assert repo.is_connected
    assert target.exists()


def test_repeated_access_reuses_one_connection(tmp_path):
    repo = LazyRepository(tmp_path / "mailbox.sqlite3")

    first = repo.con
    second = repo.con

    assert first is second, "one connection, not one per attribute access"


def test_close_on_an_unused_repository_does_not_connect(tmp_path):
    """Shutting down without ever touching the database must not open it."""
    target = tmp_path / "mailbox.sqlite3"
    repo = LazyRepository(target)

    repo.close()

    assert not repo.is_connected
    assert not target.exists()


def test_close_closes_a_connected_repository(tmp_path):
    repo = LazyRepository(tmp_path / "mailbox.sqlite3")
    repo.con.execute("SELECT 1")

    repo.close()

    # Repository.close() sets con to None; the proxy forwards the read.
    assert repo.con is None


def test_methods_forward_to_a_real_repository(tmp_path):
    repo = LazyRepository(tmp_path / "mailbox.sqlite3")

    # A real query through a real Repository method, via the proxy.
    assert repo.accounts() == []
    assert isinstance(repo.connect_now(), Repository)


def test_attribute_writes_reach_the_real_repository(tmp_path):
    repo = LazyRepository(tmp_path / "mailbox.sqlite3")

    repo.con = None

    assert repo.is_connected, "the write resolved the proxy"
    assert repo.connect_now().con is None, "the write landed on the real object"


def test_repr_says_whether_it_is_connected(tmp_path):
    repo = LazyRepository(tmp_path / "mailbox.sqlite3")
    assert "not connected" in repr(repo)

    repo.con
    assert "not connected" not in repr(repo)


# ── the module binding ────────────────────────────────────────────────


@pytest.fixture
def reloaded_main(tmp_path, monkeypatch):
    """Reload backend.app.main against a database that does not exist."""
    target = tmp_path / "import-probe.sqlite3"
    monkeypatch.setenv("ALFRED_RUNTIME_TOKEN", "lazy-repo-test-token")
    monkeypatch.setenv("ALFRED_DATABASE_PATH", str(target))

    from backend.app import config as config_mod
    from backend.app import main as main_mod

    importlib.reload(config_mod)
    importlib.reload(main_mod)
    yield main_mod, target

    monkeypatch.delenv("ALFRED_RUNTIME_TOKEN")
    # Restore the scratch default, never "unset" — see conftest.
    monkeypatch.setenv("ALFRED_DATABASE_PATH", str(conftest.SESSION_DATABASE))
    importlib.reload(config_mod)
    importlib.reload(main_mod)


def test_importing_backend_app_main_creates_no_database(reloaded_main):
    """The regression this whole file exists for."""
    main_mod, target = reloaded_main

    assert not target.exists(), (
        "importing backend.app.main created a database; a test that reloads "
        "it would do this to the user's real mailbox"
    )
    assert not main_mod.repo.is_connected


def test_the_app_lifespan_opens_the_database(reloaded_main):
    """Deferring the connection must not defer the failure.

    If the lifespan did not force it, an unopenable database would surface
    as a 500 on the first request instead of a startup error.
    """
    main_mod, target = reloaded_main
    assert not main_mod.repo.is_connected

    with TestClient(main_mod.app):
        assert main_mod.repo.is_connected, "the lifespan opened the database"
        assert target.exists()


def test_a_real_repository_satisfies_the_same_contract(tmp_path):
    """`lifespan` calls connect_now() on whatever is bound to `repo`.

    test_model_endpoints substitutes a real Repository for the module
    binding, so a Repository must answer connect_now() and is_connected too
    — otherwise the lifespan raises AttributeError on startup, which is
    exactly what happened when connect_now() was added only to the proxy.
    """
    real = Repository(tmp_path / "real.sqlite3")

    assert real.connect_now() is real
    assert real.is_connected
    real.close()
    assert not real.is_connected
