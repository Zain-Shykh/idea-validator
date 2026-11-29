# A7 Profile, Session and Cache

## Specification

A0/A1 and the existing Z7/Z8 clients on main are the dependencies. A7 owns the internal M2 interfaces and persistence. A8 owns trusted Gateway identity, JWT, public routing and SSE.

| Scope | Acceptance |
|---|---|
| M2-1/3/6, DATA-2/9 | Scoped repeatable Alembic upgrade, relational ownership, real PostgreSQL through M3, restart and failed write evidence |
| U1/U9 | Versioned profiles, ordered idea history, latest stored verdict comparison, missing/foreign records return 404 |
| M2-2/4/5 | Actual M3 key and Redis hit/miss/expiry, isolated owner keys, caller degradation rules, cache metric and no false hit |
| S4 preparation | Existing caller and A1 fixture continue to work. Scoped Compose, strict Kubernetes validation and separate cluster status |

## Plan

1. Implement migrations and repository ownership primitives.
2. Implement typed routes, transactional operations and Redis. Retain the explicit A1 fixture.
3. Exercise the actual M3 client against disposable stores, then package and record evidence.
