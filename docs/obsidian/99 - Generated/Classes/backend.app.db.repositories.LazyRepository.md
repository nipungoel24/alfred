---
type: class
generated: true
language: python
layer: database
module: backend.app.db.repositories
qualified_name: backend.app.db.repositories.LazyRepository
source: backend/app/db/repositories.py
line: 28
status: active
tags: [database, class]
---

# LazyRepository

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

A `Repository` that connects on first use, not when it is created.

## Location

`backend/app/db/repositories.py:28`

## Called By

- [[backend.tests.test_lazy_repository.test_attribute_writes_reach_the_real_repository|test_attribute_writes_reach_the_real_repository]]
- [[backend.tests.test_lazy_repository.test_close_closes_a_connected_repository|test_close_closes_a_connected_repository]]
- [[backend.tests.test_lazy_repository.test_close_on_an_unused_repository_does_not_connect|test_close_on_an_unused_repository_does_not_connect]]
- [[backend.tests.test_lazy_repository.test_creating_one_opens_nothing|test_creating_one_opens_nothing]]
- [[backend.tests.test_lazy_repository.test_methods_forward_to_a_real_repository|test_methods_forward_to_a_real_repository]]
- [[backend.tests.test_lazy_repository.test_repeated_access_reuses_one_connection|test_repeated_access_reuses_one_connection]]
- [[backend.tests.test_lazy_repository.test_repr_says_whether_it_is_connected|test_repr_says_whether_it_is_connected]]
- [[backend.tests.test_lazy_repository.test_the_first_attribute_access_connects|test_the_first_attribute_access_connects]]

## Side Effects

- none statically observed
