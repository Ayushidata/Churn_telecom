import sqlite3, pandas as pd
con = sqlite3.connect("data/telecom.db")
con.execute("DROP VIEW IF EXISTS v_customer_scored")
con.execute("""CREATE VIEW v_customer_scored AS SELECT c.*, s.segment, p.churn_probability, p.risk_decile
               FROM customers c JOIN segments s USING(customer_id) JOIN churn_scores p USING(customer_id)""")
for t in ["v_customer_scored", "v_cohort_retention", "v_segment_kpis", "v_churn_by_dimension"]:
    pd.read_sql(f"select * from {t}", con).to_csv(f"powerbi/{t}.csv", index=False)
print("exported")
