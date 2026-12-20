import sqlite3, pandas as pd
con = sqlite3.connect("data/telecom.db")
pd.read_csv("data/telecom_customers.csv").to_sql("customers", con, if_exists="replace", index=False)
con.execute("CREATE INDEX IF NOT EXISTS ix_c ON customers(customer_id)")
con.executescript("DROP TABLE IF EXISTS segments; CREATE TABLE segments(customer_id TEXT, segment TEXT);")
con.executescript(open("sql/views.sql").read().replace("DROP VIEW IF EXISTS v_segment_kpis;","DROP VIEW IF EXISTS v_segment_kpis;")) 
con.commit(); print(con.execute("select count(*), avg(churned) from customers").fetchone())
