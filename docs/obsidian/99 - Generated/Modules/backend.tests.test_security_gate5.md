---
type: module
generated: true
language: python
layer: backend
qualified_name: backend.tests.test_security_gate5
source: backend/tests/test_security_gate5.py
status: active
tags: [module, backend]
---

# backend.tests.test_security_gate5

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Source

`backend/tests/test_security_gate5.py`

## Imports

- `GmailProvider` ← `backend.app.mail.providers.gmail.GmailProvider`
- `Path` ← `pathlib.Path`
- `Repository` ← `backend.app.db.repositories.Repository`
- `SecureStoreUnavailable` ← `backend.app.db.secure_store.SecureStoreUnavailable`
- `TestClient` ← `fastapi.testclient.TestClient`
- `ast` ← `ast`
- `asyncio` ← `asyncio`
- `json` ← `json`
- `main_mod` ← `backend.app.main`
- `parse_qs` ← `urllib.parse.parse_qs`
- `sys` ← `sys`
- `urlparse` ← `urllib.parse.urlparse`

## Functions

- [[backend.tests.test_security_gate5._assert_uniform_error|_assert_uniform_error]]
- [[backend.tests.test_security_gate5.test_secure_store_unavailable_uses_uniform_error_envelope._boom|_boom]]

## Tests

- [[backend.tests.test_security_gate5.test_docs_and_openapi_are_blocked_when_frozen|test_docs_and_openapi_are_blocked_when_frozen]]
- [[backend.tests.test_security_gate5.test_docs_and_openapi_are_blocked_when_runtime_token_is_set|test_docs_and_openapi_are_blocked_when_runtime_token_is_set]]
- [[backend.tests.test_security_gate5.test_gmail_get_auth_url_percent_encodes_all_parameters|test_gmail_get_auth_url_percent_encodes_all_parameters]]
- [[backend.tests.test_security_gate5.test_http_404_uses_uniform_error_envelope|test_http_404_uses_uniform_error_envelope]]
- [[backend.tests.test_security_gate5.test_openapi_remains_available_in_dev_mode|test_openapi_remains_available_in_dev_mode]]
- [[backend.tests.test_security_gate5.test_repository_ping_and_requeue_interrupted_jobs|test_repository_ping_and_requeue_interrupted_jobs]]
- [[backend.tests.test_security_gate5.test_secure_store_unavailable_uses_uniform_error_envelope|test_secure_store_unavailable_uses_uniform_error_envelope]]
- [[backend.tests.test_security_gate5.test_tauri_capabilities_are_least_privilege|test_tauri_capabilities_are_least_privilege]]
- [[backend.tests.test_security_gate5.test_tauri_installer_disables_downgrades_and_pins_webview_mode|test_tauri_installer_disables_downgrades_and_pins_webview_mode]]
- [[backend.tests.test_security_gate5.test_unauthorized_401_uses_uniform_error_envelope|test_unauthorized_401_uses_uniform_error_envelope]]
- [[backend.tests.test_security_gate5.test_validation_422_uses_uniform_error_envelope|test_validation_422_uses_uniform_error_envelope]]
- [[backend.tests.test_security_gate5.test_zero_bare_except_or_broad_except_pass_in_backend|test_zero_bare_except_or_broad_except_pass_in_backend]]
- [[backend.tests.test_security_gate5.test_zero_print_calls_in_backend_app|test_zero_print_calls_in_backend_app]]
- [[backend.tests.test_security_gate5.test_zero_raw_sql_in_main_py|test_zero_raw_sql_in_main_py]]

## Constants

- `ROOT`
