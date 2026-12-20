DROP VIEW IF EXISTS v_customer_base;
CREATE VIEW v_customer_base AS
SELECT c.*, strftime('%Y-%m', signup_date) AS cohort,
  (CAST(strftime('%Y','2024-12-31') AS INT)*12 + CAST(strftime('%m','2024-12-31') AS INT))
 -(CAST(strftime('%Y',signup_date) AS INT)*12 + CAST(strftime('%m',signup_date) AS INT)) AS observed_months,
  CASE WHEN churn_date IS NULL THEN NULL
       ELSE (CAST(strftime('%Y',churn_date) AS INT)*12 + CAST(strftime('%m',churn_date) AS INT))
           -(CAST(strftime('%Y',signup_date) AS INT)*12 + CAST(strftime('%m',signup_date) AS INT)) END AS churn_month_idx
FROM customers c;

DROP VIEW IF EXISTS v_cohort_retention;
CREATE VIEW v_cohort_retention AS
WITH RECURSIVE k(n) AS (SELECT 0 UNION ALL SELECT n+1 FROM k WHERE n < 30)
SELECT cohort, n AS month_offset, COUNT(*) AS cohort_size,
       SUM(CASE WHEN churn_month_idx IS NULL OR churn_month_idx > n THEN 1 ELSE 0 END) AS retained,
       ROUND(1.0*SUM(CASE WHEN churn_month_idx IS NULL OR churn_month_idx > n THEN 1 ELSE 0 END)/COUNT(*),4) AS retention_rate
FROM v_customer_base b JOIN k ON k.n <= b.observed_months
GROUP BY cohort, n;

DROP VIEW IF EXISTS v_churn_by_dimension;
CREATE VIEW v_churn_by_dimension AS
SELECT 'contract' AS dim, contract AS value, COUNT(*) n, ROUND(AVG(churned),4) churn_rate, ROUND(AVG(monthly_charges),0) arpu FROM customers GROUP BY 2
UNION ALL SELECT 'internet_service', internet_service, COUNT(*), ROUND(AVG(churned),4), ROUND(AVG(monthly_charges),0) FROM customers GROUP BY 2
UNION ALL SELECT 'payment_method', payment_method, COUNT(*), ROUND(AVG(churned),4), ROUND(AVG(monthly_charges),0) FROM customers GROUP BY 2
UNION ALL SELECT 'region', region, COUNT(*), ROUND(AVG(churned),4), ROUND(AVG(monthly_charges),0) FROM customers GROUP BY 2;

DROP VIEW IF EXISTS v_segment_kpis;
CREATE VIEW v_segment_kpis AS
SELECT s.segment, COUNT(*) customers, ROUND(AVG(c.churned),4) churn_rate, ROUND(AVG(c.monthly_charges),0) avg_monthly_charges,
       ROUND(AVG(c.tenure_months),1) avg_tenure, ROUND(AVG(c.support_tickets_90d),2) avg_tickets,
       ROUND(AVG(c.late_payments_12m),2) avg_late_payments, ROUND(SUM(c.monthly_charges*c.churned)*12,0) annualised_revenue_lost
FROM customers c JOIN segments s USING(customer_id) GROUP BY s.segment;
