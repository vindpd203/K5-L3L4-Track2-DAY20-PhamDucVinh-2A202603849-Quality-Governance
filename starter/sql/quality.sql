-- Q01
SELECT e.unit_id FROM scope e
LEFT JOIN ledger l USING (order_id, source_seq)
-- Missing ledger row (join key NULL) or amount differs; IS DISTINCT FROM is NULL-safe.
WHERE l.order_id IS NULL OR e.amount_vnd IS DISTINCT FROM l.amount_vnd
-- Q02
SELECT e.unit_id FROM scope e
LEFT JOIN status_snapshot s USING (order_id, cutoff_utc)
-- Missing snapshot at the same cutoff, or status differs.
WHERE s.order_id IS NULL OR e.status IS DISTINCT FROM s.status
-- Q03
SELECT unit_id FROM scope
-- \s covers space, tab and newline; DuckDB trim() only strips spaces.
WHERE customer_id IS NULL OR regexp_matches(customer_id, '^\s*$')
-- Q04
SELECT unit_id FROM scope
-- Original-type flag first (cast amount hides floats), then NULL/negative, then status domain.
WHERE amount_is_integer IS NOT TRUE
   OR amount_vnd IS NULL OR amount_vnd < 0
   OR status IS NULL OR status NOT IN ('pending', 'paid', 'cancelled', 'refunded')
-- Q05
SELECT unit_id FROM scope
GROUP BY order_id, source_seq, unit_id
-- Each duplicated source key counts once.
HAVING count(*) > 1
-- Q06
SELECT unit_id FROM scope
-- epoch() keeps sub-second precision; date_diff('second') only counts boundaries.
WHERE epoch(ingest_ts) - epoch(event_at) IS NULL
   OR epoch(ingest_ts) - epoch(event_at) < 0
   OR epoch(ingest_ts) - epoch(event_at) > 300
