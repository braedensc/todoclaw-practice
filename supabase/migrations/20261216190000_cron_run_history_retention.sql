-- Migration: bound pg_cron's run log — purge cron.job_run_details rows older than 7 days, daily.
--
-- Incident (2026-12-16): prod was restricted by Supabase for `exceed_db_size_quota` (Free plan limit
-- 500 MB) — its API gateway answered every request, login included, with HTTP 402 and the
-- restriction message. The whole database was 1,555 MB, of which cron.job_run_details was 1,538 MB; every app table
-- together was a few MB. pg_cron writes one row per run, and the two dispatch jobs
-- (`dispatch-messages`, `dispatch-reminders`) fire every minute, so the log gained ~2,880 rows/day —
-- 462k rows since 2026-07-09, nearly all `succeeded` — and NOTHING ever deleted them. pg_cron has no
-- built-in retention. The table was emptied by hand on prod (truncate); this migration makes sure it
-- can never grow unbounded again.
--
-- Fix: a third cron job that deletes run-log rows older than 7 days, once a day at 03:17 UTC (an
-- off-the-hour minute, so it doesn't share a tick with anything scheduled on the hour). Steady state
-- is ~7 days x ~2,881 runs/day ≈ 20k rows — a few tens of MB at most, with autovacuum reusing the
-- freed pages, so the table plateaus instead of growing. 7 days keeps far more than anything reads:
-- the cron-health workflow (.github/workflows/cron-health.yml) only looks back 30 minutes, and a week
-- is enough to debug a failed run after the fact.
--
-- Age is `coalesce(end_time, start_time)`: a finished run is aged by when it ended; one that never
-- recorded an end (e.g. cut off by a server restart) falls back to when it started, so it ages out too
-- instead of being kept forever.
--
-- Why not other log tables: net._http_response (pg_net's response log, written by the same two jobs)
-- is ALREADY self-purging — pg_net deletes responses older than its `pg_net.ttl` (default 6 hours);
-- prod held 720 rows ≈ 6h x 2/min, confirming it. App tables in `public` are bounded by per-user row
-- caps, which scripts/check-write-caps.mjs enforces. The cron schema is the one place no guard looked.
--
-- cron.schedule upserts by job name, so re-running this migration is safe. The job body touches no
-- Vault secret and no app table, so it does the same (harmless) thing on local and fresh stacks.
--
-- ----------------------------------------------------------------------------
-- Down path (manual reversal): select cron.unschedule('purge-cron-run-history');
--   (the run log then grows unbounded again — see the incident above before doing this).
-- ----------------------------------------------------------------------------

create extension if not exists pg_cron;

select cron.schedule(
  'purge-cron-run-history',
  '17 3 * * *',
  $$
  delete from cron.job_run_details
   where coalesce(end_time, start_time) < now() - interval '7 days'
  $$
);
