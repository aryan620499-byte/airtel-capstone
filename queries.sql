-- name: q01_filter
SELECT subscriber_id,
    name,
    city,
    monthly_charges_inr
FROM subscribers
WHERE city IN ('Delhi', 'Pune')
    AND monthly_charges_inr BETWEEN 600 AND 900
    AND name LIKE 'A%'
ORDER BY monthly_charges_inr DESC,
    subscriber_id
LIMIT 10 OFFSET 5;
-- name: q02_plan_summary
SELECT p.plan_id,
    COUNT(s.subscriber_id) AS subscribers,
    AVG(s.monthly_charges_inr) AS avg_charges_inr,
    SUM(s.churned) * 100.0 / COUNT(s.subscriber_id) AS churn_rate_pct
FROM plans p
    INNER JOIN subscribers s ON p.plan_id = s.plan_id
GROUP BY p.plan_id;
-- name: q03_plan_leftjoin
SELECT p.plan_id,
    p.plan_name,
    COUNT(s.subscriber_id) AS subscribers
FROM plans p
    LEFT JOIN subscribers s ON p.plan_id = s.plan_id
GROUP BY p.plan_id,
    p.plan_name;
-- name: q04_idle_agents
SELECT a.agent_id,
    a.agent_name
FROM agents a
    LEFT JOIN tickets t ON a.agent_id = t.agent_id
WHERE t.ticket_id IS NULL;
-- name: q05_set_operations
WITH billing AS (
    SELECT DISTINCT subscriber_id
    FROM tickets
    WHERE category = 'billing'
),
router AS (
    SELECT DISTINCT subscriber_id
    FROM tickets
    WHERE category = 'router'
)
SELECT (
        SELECT COUNT(*)
        FROM (
                SELECT subscriber_id
                FROM billing
                UNION ALL
                SELECT subscriber_id
                FROM router
            )
    ) AS n_union_all,
    (
        SELECT COUNT(*)
        FROM (
                SELECT subscriber_id
                FROM billing
                UNION
                SELECT subscriber_id
                FROM router
            )
    ) AS n_union,
    (
        SELECT COUNT(*)
        FROM (
                SELECT subscriber_id
                FROM billing
                INTERSECT
                SELECT subscriber_id
                FROM router
            )
    ) AS n_intersect,
    (
        SELECT COUNT(*)
        FROM (
                SELECT subscriber_id
                FROM billing
                EXCEPT
                SELECT subscriber_id
                FROM router
            )
    ) AS n_billing_only;
-- name: q06_slow_billing_subscribers
WITH closed_billing AS (
    SELECT subscriber_id,
        resolution_hours
    FROM tickets
    WHERE category = 'billing'
        AND resolution_hours IS NOT NULL
),
sub_averages AS (
    SELECT subscriber_id,
        COUNT(*) AS n_tickets,
        AVG(resolution_hours) AS avg_hours
    FROM closed_billing
    GROUP BY subscriber_id
)
SELECT subscriber_id,
    n_tickets,
    avg_hours
FROM sub_averages
WHERE avg_hours > (
        SELECT AVG(resolution_hours)
        FROM closed_billing
    )
ORDER BY avg_hours DESC,
    subscriber_id
LIMIT 5;
-- name: q07_top_per_city
WITH ranked AS (
    SELECT city,
        subscriber_id,
        monthly_charges_inr,
        ROW_NUMBER() OVER (
            PARTITION BY city
            ORDER BY monthly_charges_inr DESC,
                subscriber_id
        ) AS row_num,
        RANK() OVER (
            PARTITION BY city
            ORDER BY monthly_charges_inr DESC
        ) AS rnk,
        DENSE_RANK() OVER (
            PARTITION BY city
            ORDER BY monthly_charges_inr DESC
        ) AS dense_rnk
    FROM subscribers
),
city_avgs AS (
    SELECT city,
        AVG(monthly_charges_inr) AS city_avg_charges_inr
    FROM subscribers
    GROUP BY city
)
SELECT r.city,
    r.subscriber_id,
    r.monthly_charges_inr,
    r.row_num,
    r.rnk,
    r.dense_rnk,
    c.city_avg_charges_inr
FROM ranked r
    INNER JOIN city_avgs c ON r.city = c.city
WHERE r.row_num <= 3
ORDER BY r.city,
    r.row_num;
-- name: q08_usage_trend
SELECT subscriber_id,
    MAX(
        CASE
            WHEN month = '2026-10' THEN data_used_gb
        END
    ) AS usage_oct_gb,
    MAX(
        CASE
            WHEN month = '2026-09' THEN data_used_gb
        END
    ) AS usage_sep_gb,
    ROUND(
        (
            MAX(
                CASE
                    WHEN month = '2026-10' THEN data_used_gb
                END
            ) - MAX(
                CASE
                    WHEN month = '2026-09' THEN data_used_gb
                END
            )
        ) / MAX(
            CASE
                WHEN month = '2026-09' THEN data_used_gb
            END
        ) * 100.0,
        2
    ) AS usage_change_pct,
    ROUND(
        AVG(
            CASE
                WHEN month IN ('2026-08', '2026-09', '2026-10') THEN data_used_gb
            END
        ),
        2
    ) AS usage_3m_avg_gb
FROM monthly_usage
GROUP BY subscriber_id;
-- name: q09_features
WITH tickets_90d AS (
    SELECT subscriber_id,
        COUNT(*) AS tickets_90d,
        AVG(resolution_hours) AS avg_resolution_hours,
        SUM(
            CASE
                WHEN priority = 'High' THEN 1
                ELSE 0
            END
        ) AS high_priority_tickets
    FROM tickets
    GROUP BY subscriber_id
),
usage_trend AS (
    SELECT subscriber_id,
        (
            MAX(
                CASE
                    WHEN month = '2026-10' THEN data_used_gb
                END
            ) - MAX(
                CASE
                    WHEN month = '2026-09' THEN data_used_gb
                END
            )
        ) / MAX(
            CASE
                WHEN month = '2026-09' THEN data_used_gb
            END
        ) * 100.0 AS usage_change_pct,
        AVG(
            CASE
                WHEN month <= '2026-10' THEN data_used_gb
            END
        ) OVER (
            PARTITION BY subscriber_id
            ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS usage_3m_avg_gb
    FROM monthly_usage
    GROUP BY subscriber_id
)
SELECT s.subscriber_id,
    p.line,
    s.contract,
    s.tenure_months,
    s.monthly_charges_inr,
    s.support_calls_30d,
    s.autopay,
    t.tickets_90d,
    ROUND(t.avg_resolution_hours, 2) AS avg_resolution_hours,
    t.high_priority_tickets,
    ROUND(u.usage_change_pct, 2) AS usage_change_pct,
    ROUND(u.usage_3m_avg_gb, 2) AS usage_3m_avg_gb,
    s.cancellation_reason,
    s.retention_offer_declined,
    s.churned
FROM subscribers s
    INNER JOIN plans p ON s.plan_id = p.plan_id
    LEFT JOIN tickets_90d t ON s.subscriber_id = t.subscriber_id
    LEFT JOIN usage_trend u ON s.subscriber_id = u.subscriber_id
ORDER BY s.subscriber_id;