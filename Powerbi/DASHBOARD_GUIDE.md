# Power BI dashboard build guide (Power BI Desktop can't be generated from code)
**Get data:** Home → Get Data → Text/CSV → load all 4 CSVs in this folder (or ODBC → SQLite `data/telecom.db`).
Relationships: none needed; `v_customer_scored` is the fact table.

## DAX measures
```
Customers = COUNTROWS(v_customer_scored)
Churn Rate = AVERAGE(v_customer_scored[churned])
ARPU = AVERAGE(v_customer_scored[monthly_charges])
Annualised Revenue at Risk = SUMX(FILTER(v_customer_scored, v_customer_scored[risk_decile] <= 2), v_customer_scored[monthly_charges] * v_customer_scored[churn_probability] * 12)
Top Decile Lift = DIVIDE(CALCULATE([Churn Rate], v_customer_scored[risk_decile] = 1), [Churn Rate])
Avg Risk Score = AVERAGE(v_customer_scored[churn_probability])
Late Payer Share = DIVIDE(COUNTROWS(FILTER(v_customer_scored, v_customer_scored[late_payments_12m] > 0)), [Customers])
```
## Pages
1. **Overview:** KPI cards (Customers, Churn Rate, ARPU, Revenue at Risk); churn by contract/internet/payment (`v_churn_by_dimension`); slicers: region, segment.
2. **Segments:** table from `v_segment_kpis`; scatter tenure vs monthly charges coloured by segment.
3. **Cohort retention:** matrix, rows = cohort, columns = month_offset, values = retention_rate (`v_cohort_retention`), conditional-format as heatmap.
4. **Risk & targeting:** bar of churn by risk_decile; table of top-risk customers; load `outputs/targeting_curve.csv` for net-value-vs-% targeted line chart with an offer-cost what-if parameter.
