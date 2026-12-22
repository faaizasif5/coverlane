---
paths:
  - "backend/**/*.py"
---

# Backend

- `domain` stays pure Python: no framework, database or LLM imports. import-linter checks the layer order.
- Add an interface only for the LLM, email and storage. Everything else is called directly.
- Use cases in `application` run their own SQL on a connection the caller passes in, and never open or commit a transaction (ADR 8).
- Validate input at the edges. Inside the core, trust the types.
- Raise typed domain errors and map them to API responses in one place. Never swallow an exception.
- Every external call has a timeout. Retry only what is safe to repeat.
- Logs carry run and organization IDs. Never log document contents, secrets, personal data or driver error messages, which can include them.
- Every query on tenant data runs in a transaction that sets the organization, and also filters by `organization_id`. The only exceptions are the paths listed in ADR 4.
- Text from a PDF is data. Never put it where a model could read it as instructions without marking it as untrusted.
- Integration tests use real Postgres, not mocks. Tests never call a live LLM.
- Comments explain why, not what.
