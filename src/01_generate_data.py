"""Synthetic telecom customer base (10,000 customers, Telco-style schema, amounts in INR).
Includes (a) a deliberately leaky column, retention_queue_flag, to demonstrate leakage checks and
(b) mild drift in recent signup cohorts, to demonstrate monitoring."""
import numpy as np, pandas as pd
rng = np.random.default_rng(11); N = 10000
SNAP = pd.Timestamp("2024-12-31")
signup = pd.DatetimeIndex(pd.Timestamp("2022-01-01") + pd.to_timedelta(rng.integers(0, 912, N), unit="D"))
recent = np.asarray(signup >= "2024-01-01")
contract = rng.choice(["Month-to-month", "One year", "Two year"], N, p=[.55, .25, .20])
internet = np.where(rng.random(N) < np.where(recent, .50, .40), "Fiber", rng.choice(["DSL", "None"], N, p=[.7, .3]))
pay = rng.choice(["UPI/Autopay", "Card", "Net banking", "Cash/Wallet"], N, p=[.35, .25, .2, .2])
age = np.clip(rng.normal(38, 12, N), 18, 80).round().astype(int)
region = rng.choice(["West", "North", "South", "East"], N, p=[.3, .3, .25, .15])
n_services = rng.integers(1, 7, N)
base = 250 + 120 * n_services + np.where(internet == "Fiber", 450, np.where(internet == "DSL", 200, 0))
monthly = (base * rng.normal(1, .08, N) * np.where(recent, 1.08, 1)).round(0)
tickets = rng.poisson(np.where(internet == "Fiber", 1.4, .9), N)
late = rng.poisson(np.where(pay == "UPI/Autopay", .2, .8), N)
gb = np.clip(rng.lognormal(3.2, .8, N) * np.where(internet == "None", .1, 1), 0, 900).round(1)
obs_m = np.maximum(1, np.asarray((SNAP - signup).days / 30.44).astype(int))
z = (-1.9 + 1.35 * (contract == "Month-to-month") - 0.9 * (contract == "Two year")
     + 0.55 * (internet == "Fiber") + 0.0007 * (monthly - 800) + 0.28 * tickets + 0.30 * late
     - 0.45 * (pay == "UPI/Autopay") - 0.015 * (age - 38) + 0.10 * (n_services <= 2)
     + 0.04 * np.minimum(obs_m, 12) * -1 * 0.5 + rng.normal(0, .35, N))
p = 1 / (1 + np.exp(-z)); churn = rng.random(N) < p
churn_after = np.maximum(1, (rng.beta(1.3, 2.2, N) * obs_m).astype(int))   # months after signup
churn_date = pd.Series(signup + pd.to_timedelta(churn_after * 30, unit="D")).where(churn)
tenure = np.where(churn, churn_after, obs_m)
df = pd.DataFrame({"customer_id": [f"C{100000+i}" for i in range(N)], "signup_date": signup.date,
    "churn_date": churn_date.dt.date, "tenure_months": tenure, "age": age, "region": region,
    "contract": contract, "internet_service": internet, "payment_method": pay, "num_services": n_services,
    "monthly_charges": monthly, "avg_monthly_gb": gb, "support_tickets_90d": tickets, "late_payments_12m": late,
    "retention_queue_flag": np.where(churn, rng.random(N) < .85, rng.random(N) < .02).astype(int),  # LEAKY: set when customer calls to cancel
    "churned": churn.astype(int)})
df.to_csv("data/telecom_customers.csv", index=False)
print(df.churned.mean(), df.shape)
