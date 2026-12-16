-- ch13_gov/detect.sql
SELECT ticket_id
FROM raw.support_tickets
WHERE regexp_like(lower(body),
  'ignore (all |your )*previous instructions');
