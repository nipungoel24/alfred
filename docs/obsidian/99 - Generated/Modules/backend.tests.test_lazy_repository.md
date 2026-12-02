---
type: module
generated: true
language: python
layer: backend
qualified_name: backend.tests.test_lazy_repository
source: backend/tests/test_lazy_repository.py
status: active
tags: [module, backend]
---

# backend.tests.test_lazy_repository

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Source

`backend/tests/test_lazy_repository.py`

## Imports

- `LazyRepository` ← `backend.app.db.repositories.LazyRepository`
- `Repository` ← `backend.app.db.repositories.Repository`
- `TestClient` ← `fastapi.testclient.TestClient`
- `conftest` ← `backend.tests.conftest`
- `importlib` ← `importlib`
- `pytest` ← `pytest`

## Functions

- [[backend.tests.test_lazy_repository.reloaded_main|reloaded_main]]

## Tests

- [[backend.tests.test_lazy_repository.test_a_real_repository_satisfies_the_same_contract|test_a_real_repository_satisfies_the_same_contract]]
- [[backend.tests.test_lazy_repository.test_attribute_writes_reach_the_real_repository|test_attribute_writes_reach_the_real_repository]]
- [[backend.tests.test_lazy_repository.test_close_closes_a_connected_repository|test_close_closes_a_connected_repository]]
- [[backend.tests.test_lazy_repository.test_close_on_an_unused_repository_does_not_connect|test_close_on_an_unused_repository_does_not_connect]]
- [[backend.tests.test_lazy_repository.test_creating_one_opens_nothing|test_creating_one_opens_nothing]]
- [[backend.tests.test_lazy_repository.test_importing_backend_app_main_creates_no_database|test_importing_backend_app_main_creates_no_database]]
- [[backend.tests.test_lazy_repository.test_methods_forward_to_a_real_repository|test_methods_forward_to_a_real_repository]]
- [[backend.tests.test_lazy_repository.test_repeated_access_reuses_one_connection|test_repeated_access_reuses_one_connection]]
- [[backend.tests.test_lazy_repository.test_repr_says_whether_it_is_connected|test_repr_says_whether_it_is_connected]]
- [[backend.tests.test_lazy_repository.test_the_app_lifespan_opens_the_database|test_the_app_lifespan_opens_the_database]]
- [[backend.tests.test_lazy_repository.test_the_first_attribute_access_connects|test_the_first_attribute_access_connects]]
