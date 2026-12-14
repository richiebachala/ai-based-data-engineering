-- Four teams, four definitions of "active customer" (as of 2026-06-30).
-- Run: see ch01_foundations/README.md, Listing 1-4.
-- Dates are DATE literals: Trino will not compare a date to a string.
SELECT 'sales_ops' AS team, COUNT(DISTINCT customer_id) AS active_customers
FROM opspulse.raw.erp_orders
-- Sales operations: any order dated on or after 2026-04-01 (~90 days).
WHERE order_date >= DATE '2026-04-01'
UNION ALL
SELECT 'customer_success', COUNT(DISTINCT customer_id)
FROM opspulse.raw.support_tickets
-- Customer success: a ticket opened on or after 2026-06-01 (30 days).
WHERE created_at >= DATE '2026-06-01'
UNION ALL
SELECT 'product_analytics', COUNT(DISTINCT customer_id)
FROM opspulse.raw.iot_telemetry
-- Product analytics: an event on or after 2026-06-01; ~4% of events
-- have no timestamp and are ignored.
WHERE CAST(event_timestamp AS DATE) >= DATE '2026-06-01'
UNION ALL
SELECT 'finance', COUNT(DISTINCT customer_id)
FROM opspulse.raw.erp_orders
-- Finance: a PAID order dated on or after 2026-04-01.
WHERE status = 'PAID' AND order_date >= DATE '2026-04-01'
ORDER BY active_customers DESC
