import sqlite3, pandas as pd, numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
con = sqlite3.connect("data/telecom.db")
df = pd.read_sql("select * from customers", con)
X = df[["tenure_months", "monthly_charges", "avg_monthly_gb", "support_tickets_90d", "late_payments_12m", "num_services"]].copy()
X["mtm"] = (df.contract == "Month-to-month").astype(int)
km = KMeans(4, n_init=10, random_state=0).fit(StandardScaler().fit_transform(X))
df["cl"] = km.labels_
prof = df.groupby("cl").agg(t=("tenure_months", "mean"), ch=("monthly_charges", "mean"), tk=("support_tickets_90d", "mean"),
                            lp=("late_payments_12m", "mean"), mtm=("contract", lambda s: (s == "Month-to-month").mean()), churn=("churned", "mean"))
names = {}
names[prof.churn.idxmax()] = "At-risk: high friction"
rest = prof.drop(prof.churn.idxmax())
names[rest.ch.idxmax()] = "High-value premium"
rest = rest.drop(rest.ch.idxmax())
names[rest.t.idxmax()] = "Loyal long-tenure"
for i in prof.index:
    names.setdefault(i, "Light-usage / price-sensitive")
df["segment"] = df.cl.map(names)
df[["customer_id", "segment"]].to_sql("segments", con, if_exists="replace", index=False)
print(pd.read_sql("select * from v_segment_kpis", con).to_string(index=False))
