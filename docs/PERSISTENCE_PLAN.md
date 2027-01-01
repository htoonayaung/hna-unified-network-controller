# Persistence integration plan (PostgreSQL-compatible)

Current lab store: SQLite, one transaction per cycle:
- `observations(ts, device, section, status, payload JSON)`
- `cycles(ts, duration_s, ok, failed, cpu_s, rss_mb, db_bytes)`
- `snapshots(ts, sha256, healthy, payload JSON)` — atomic with the cycle.

PostgreSQL mapping (no schema change to payloads):
- `observations`: `ts timestamptz, device text, section text, status text,
  payload jsonb`, index `(device, section, ts desc)`.
- `cycles`: same columns, `ts timestamptz` primary key.
- `snapshots`: `ts timestamptz PK, sha256 text, healthy boolean,
  payload jsonb`; insert in the same transaction as observations/cycle so
  readers only ever see complete cycles (atomic snapshot semantics).
- TED links additionally normalized at read time from `payload` jsonb, or
  materialized into `ted_links(snapshot_ts, directed_link_id,
  physical_link_id, src, dst, te_metric, unreserved_kbps int[8])` in the
  same transaction when CSPF reads need indexing.
- Retention: keep snapshots 7 days, observations 30 days (lab); partition
  by month in production. Writer uses `BEGIN; ... COMMIT;` with
  `ON CONFLICT (ts) DO NOTHING` for idempotent retry.
- Migration path: swap the sqlite3 connection for psycopg with the same
  three INSERTs; JSON payloads already schema-1.1 normalized.
