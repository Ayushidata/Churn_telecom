# Customer Churn Prediction & Segmentation (Telecom)
```
pip install pandas numpy scikit-learn matplotlib
python src/01_generate_data.py   # synthetic 10k-customer telecom base (INR) → data/
python src/02_build_db.py        # → data/telecom.db  (customers table; SQL views in sql/views.sql)
python src/03_segmentation.py    # KMeans (k=4) → segments table + v_segment_kpis
python src/04_model.py           # leakage checks, logistic + GBM, calibration, lift, cost-value, PSI drift
python src/05_export_powerbi.py  # CSVs for Power BI → powerbi/
```
SQL views: `v_customer_base`, `v_cohort_retention` (recursive CTE), `v_churn_by_dimension`, `v_segment_kpis`, `v_customer_scored`.
Data is synthetic (no public file used); it contains a planted leaky column and drift so the checks have something to catch.
To use the real IBM Telco churn CSV, map its columns to the schema in `01_generate_data.py`.
Power BI: see `powerbi/DASHBOARD_GUIDE.md`.
