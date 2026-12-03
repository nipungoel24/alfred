"""Gate 5 security contract and regression tests.

Pins the security invariants closed in Gate 5:
- /docs, /redoc, and /openapi.json are unreachable in packaged builds (5.15)
- Every API error uses one uniform envelope shape (5.11, F23)
- GmailProvider.get_auth_url properly percent-encodes query params (5.10, F22)
- Zero bare except or `except Exception: pass` in backend/app and sidecar.py (5.12)
- Zero print() calls in backend/app (5.13, F24)
- Zero raw SQL `.con.execute(...)` calls in backend/app/main.py (5.14, F24)
- Tauri capabilities remain least-privilege (5.19)
- Installer downgrade and WebView2 policies are explicitly pinned (5.16, 5.17)
"""

import ast
import asyncio
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from backend.app import main as main_mod
from backend.app.db.repositories import Repository
from backend.app.db.secure_store import SecureStoreUnavailable
from backend.app.mail.providers.gmail import GmailProvider

ROOT = Path(__file__).resolve().parents[2]


# ── 5.15: /docs and /openapi.json gated in packaged builds ────────────


def test_docs_and_openapi_are_blocked_when_frozen(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    client = TestClient(main_mod.app)
    for path in ("/docs", "/redoc", "/openapi.json"):
        r = client.get(path)
        assert r.status_code == 404, f"{path} must be unreachable when frozen"
        body = r.json()
        assert body["error"]["code"] == "NOT_FOUND"


def test_docs_and_openapi_are_blocked_when_runtime_token_is_set(monkeypatch):
    monkeypatch.setattr(main_mod.settings, "runtime_token", "test-secret-token")
    client = TestClient(main_mod.app)
    for path in ("/docs", "/redoc", "/openapi.json"):
        r = client.get(path, headers={"X-Alfred-Token": "test-secret-token"})
        assert r.status_code == 404, f"{path} must be unreachable in desktop runtime"
        assert r.json()["error"]["code"] == "NOT_FOUND"


def test_openapi_remains_available_in_dev_mode(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.setattr(main_mod.settings, "runtime_token", None)
    client = TestClient(main_mod.app)
    r = client.get("/openapi.json")
    assert r.status_code == 200
    assert "paths" in r.json()


# ── 5.11 (F23): Uniform API error envelope ────────────────────────────


def _assert_uniform_error(response, expected_status: int, expected_code: str):
    assert response.status_code == expected_status
    body = response.json()
    assert set(body.keys()) == {"error"}, f"unexpected keys in error body: {body}"
    err = body["error"]
    assert set(err.keys()) == {"code", "message", "details"}
    assert err["code"] == expected_code
    assert isinstance(err["message"], str) and err["message"]
    assert isinstance(err["details"], dict)


def test_http_404_uses_uniform_error_envelope(monkeypatch):
    monkeypatch.setattr(main_mod.settings, "runtime_token", None)
    client = TestClient(main_mod.app)
    _assert_uniform_error(client.get("/api/does-not-exist"), 404, "NOT_FOUND")
    _assert_uniform_error(client.post("/api/tasks/nonexistent_id/toggle"), 404, "NOT_FOUND")


def test_validation_422_uses_uniform_error_envelope(monkeypatch):
    monkeypatch.setattr(main_mod.settings, "runtime_token", None)
    client = TestClient(main_mod.app)
    r = client.patch("/api/tasks/any_id", json={"priority": "not_a_real_priority"})
    _assert_uniform_error(r, 422, "VALIDATION_ERROR")
    assert "errors" in r.json()["error"]["details"]


def test_unauthorized_401_uses_uniform_error_envelope(monkeypatch):
    monkeypatch.setattr(main_mod.settings, "runtime_token", "expected-token")
    client = TestClient(main_mod.app)
    _assert_uniform_error(client.get("/api/accounts"), 401, "UNAUTHORIZED")


def test_secure_store_unavailable_uses_uniform_error_envelope(monkeypatch):
    monkeypatch.setattr(main_mod.settings, "runtime_token", None)

    orig_repo = main_mod.repo

    class _BrokenRepo:
        def accounts(self, *_args, **_kwargs):
            raise SecureStoreUnavailable("DPAPI locked")

        def __getattr__(self, name: str):
            return getattr(orig_repo, name)

    monkeypatch.setattr(main_mod, "repo", _BrokenRepo())
    client = TestClient(main_mod.app, raise_server_exceptions=False)
    r = client.get("/api/accounts")
    _assert_uniform_error(r, 503, "CREDENTIAL_STORE_UNAVAILABLE")


# ── 5.10 (F22): get_auth_url percent-encoding ─────────────────────────


def test_gmail_get_auth_url_percent_encodes_all_parameters():
    provider = GmailProvider(client_id="client-123.apps.googleusercontent.com", client_secret="")
    redirect = "http://127.0.0.1:54321/api/accounts/gmail/callback?extra=a&b=c"
    state = "st+ate/with=special&chars"
    challenge = "chal lenge+123"

    url = asyncio.run(provider.get_auth_url(redirect, state, challenge))
    assert " " not in url, f"unencoded space leaked into OAuth URL: {url}"
    assert "select_account%20consent" in url

    parsed = urlparse(url)
    assert parsed.scheme == "https"
    assert parsed.netloc == "accounts.google.com"
    params = parse_qs(parsed.query, strict_parsing=True)
    assert params["redirect_uri"] == [redirect]
    assert params["state"] == [state]
    assert params["code_challenge"] == [challenge]
    assert params["prompt"] == ["select_account consent"]
    assert params["scope"] == [
        "https://www.googleapis.com/auth/userinfo.email https://www.googleapis.com/auth/gmail.readonly"
    ]


# ── 5.12, 5.13, 5.14: Static code hygiene & repository boundary ───────


def test_zero_bare_except_or_broad_except_pass_in_backend():
    offenders: list[str] = []
    targets = sorted(list((ROOT / "backend" / "app").rglob("*.py")) + [ROOT / "backend" / "sidecar.py"])
    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ExceptHandler):
                continue
            is_bare = node.type is None
            is_broad = isinstance(node.type, ast.Name) and node.type.id in ("Exception", "BaseException")
            body_is_pass = len(node.body) == 1 and isinstance(node.body[0], ast.Pass)
            if is_bare or (is_broad and body_is_pass):
                offenders.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    assert offenders == [], f"Forbidden silent exception handlers found: {offenders}"


def test_zero_print_calls_in_backend_app():
    offenders: list[str] = []
    for path in sorted((ROOT / "backend" / "app").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print":
                offenders.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    assert offenders == [], f"Raw print() calls found in backend/app: {offenders}"


def test_zero_raw_sql_in_main_py():
    src = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
    assert ".con.execute(" not in src, "Raw SQL belongs in Repository, not main.py"


def test_repository_ping_and_requeue_interrupted_jobs(tmp_path):
    r = Repository(tmp_path / "gate5_repo.sqlite3")
    try:
        assert r.ping() is True
        r.enqueue_job("j1", "analyze_email", "e1")
        r.con.execute("UPDATE jobs SET status='running' WHERE id='j1'")
        r.con.commit()
        r.requeue_interrupted_jobs()
        row = r.con.execute("SELECT status FROM jobs WHERE id='j1'").fetchone()
        assert row["status"] == "queued"
    finally:
        r.close()
    assert r.ping() is False


# ── 5.16, 5.17, 5.19: Desktop capabilities and installer policy ───────


def test_tauri_capabilities_are_least_privilege():
    cap_file = ROOT / "desktop" / "src-tauri" / "capabilities" / "default.json"
    cap = json.loads(cap_file.read_text(encoding="utf-8"))
    perms = set(cap["permissions"])
    assert perms == {"core:default", "opener:default"}
    assert not any(p.startswith("shell:") for p in perms)


def test_tauri_installer_disables_downgrades_and_pins_webview_mode():
    conf = json.loads((ROOT / "desktop" / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
    win = conf["bundle"]["windows"]
    assert win["allowDowngrades"] is False
    assert win["webviewInstallMode"]["type"] == "downloadBootstrapper"
