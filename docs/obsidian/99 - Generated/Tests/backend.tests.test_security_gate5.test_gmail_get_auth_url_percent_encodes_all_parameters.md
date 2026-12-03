---
type: function
generated: true
language: python
layer: test
module: backend.tests.test_security_gate5
qualified_name: backend.tests.test_security_gate5.test_gmail_get_auth_url_percent_encodes_all_parameters
source: backend/tests/test_security_gate5.py
line: 112
status: active
tags: [test, function, test]
---

# test_gmail_get_auth_url_percent_encodes_all_parameters

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Purpose inferred from usage: `test_gmail_get_auth_url_percent_encodes_all_parameters` in `backend/tests/test_security_gate5.py`.

## Location

`backend/tests/test_security_gate5.py:112`

## Signature

```python
()
```

## Calls

- `run` (`asyncio.run`, calls-inferred)
- [[backend.app.mail.providers.gmail.GmailProvider|GmailProvider]] (calls)
- `parse_qs` (`urllib.parse.parse_qs`, calls-inferred)
- `urlparse` (`urllib.parse.urlparse`, calls-inferred)

## Side Effects

- none statically observed
