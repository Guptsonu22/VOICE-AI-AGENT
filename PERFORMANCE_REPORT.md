# Performance & Reliability Report — Shramii Voice AI Agent

**Benchmark Date:** 2026-12-27  
**Environment:** Local FastAPI (`TestClient` in-process benchmark + `pytest` suite), PostgreSQL `18.3` (`127.0.0.1:5433`), MongoDB (`127.0.0.1:27017`)

---

## 1. Controlled Local API Latency Measurements (5 Iterations per Read Endpoint)

| Endpoint / Flow | Min Latency | Median Latency | Max Latency | Observed Result |
|---|---:|---:|---:|---|
| `GET /api/health` | `3.72 ms` | `4.89 ms` | `9.12 ms` | `200 OK` |
| `GET /api/dashboard/overview` | `6.37 ms` | `6.86 ms` | `20.08 ms` | `200 OK` |
| `GET /api/schedule/technicians` | `7.06 ms` | `7.37 ms` | `14.00 ms` | `200 OK` |
| `GET /api/handoffs` | `4.54 ms` | `5.03 ms` | `5.50 ms` | `200 OK` |
| `GET /api/monitoring/logs` | `10.03 ms` | `10.92 ms` | `16.15 ms` | `200 OK` |
| `GET /api/rag/documents` | `1.92 ms` | `2.57 ms` | `2.72 ms` | `200 OK` |
| `POST /api/calls/simulate` (`customer_input: "7"`) | — | `22.79 ms` | — | `200 OK` |
| `POST /api/rag/query` *(with upstream OpenAI 429 retry + local TF-IDF fallback)* | — | `1529.57 ms` | — | `200 OK` (`found_in_kb=True`) |

---

## 2. Database Query, Concurrency & Resource Management

- **Connection Pooling (`psycopg_pool.ConnectionPool`)**: PostgreSQL uses bounded connection pooling (`pool_size` configured in `PostgresRepository`) with clean lifecycle teardown on `lifespan` shutdown (`pg_repo.close()`, `mongo_repo.close()`).
- **Zero N+1 Bottleneck on Core Schedule & Handoffs Views**:
  - `get_technician_schedules_grouped` uses a single SQL `LEFT JOIN` + `JSON_AGG` aggregation across all 3 technicians and tomorrow's slots (`6.86–7.37 ms` median).
  - `/api/handoffs` bulk-fetches MongoDB handoff cases in 1 query and merges in `O(n)` via `handoff_id` lookup map.
- **Bounded Retries & Timeouts (`llm_service.py`, `knowledge_base.py`)**:
  - Set `timeout=15.0` (`LLM_TIMEOUT_SECONDS`) and `max_retries=1` on `ChatOpenAI`, preventing unbounded retry stalls when OpenAI returns `429` or times out.
  - Observed live recovery under external `HTTP 429 credit_balance_exhausted`: deterministic fallback completed `POST /api/rag/query` in `1.53s` instead of blocking or failing with `500`.
- **Thread-Safe Contention**: Verified via `test_concurrent_double_booking_threads_prevented` (`ThreadPoolExecutor` with `threading.Barrier(2)`) — PostgreSQL row-level `FOR UPDATE` locks serialized concurrent bookings cleanly with zero deadlocks or leaked connections.
- **Frontend State & Render Safety**: Added `cancelled` cleanup guards in `CallingSimulatorPage` and `DetailCollectionPage` `useEffect` hooks alongside `transcriptLoading` state, eliminating async stale-state overwrites when rapidly switching customers.
