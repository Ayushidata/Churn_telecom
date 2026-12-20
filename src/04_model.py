import sqlite3, json, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
con = sqlite3.connect("data/telecom.db")
df = pd.read_sql("select * from customers", con)
R = {}
num = ["tenure_months", "age", "num_services", "monthly_charges", "avg_monthly_gb", "support_tickets_90d", "late_payments_12m", "retention_queue_flag"]
cat = ["region", "contract", "internet_service", "payment_method"]

# ---- 1. Leakage checks: single-feature AUC + post-outcome logic ----
leak = {c: max(roc := roc_auc_score(df.churned, df[c]), 1 - roc) for c in num}
R["single_feature_auc"] = {k: round(v, 3) for k, v in sorted(leak.items(), key=lambda x: -x[1])}
dropped = [c for c, v in leak.items() if v > 0.80]
R["dropped_for_leakage"] = dropped
R["leakage_note"] = ("retention_queue_flag is recorded when a customer calls to cancel (post-outcome) -> removed. "
                     "tenure_months is measured at the churn date for churners (truncated by the outcome itself) -> removed; "
                     "in production, rebuild tenure as of the scoring date.")
num = [c for c in num if c not in dropped]

# ---- 2. Split + models ----
tr, te = train_test_split(df, test_size=0.3, stratify=df.churned, random_state=1)
pre = ColumnTransformer([("n", StandardScaler(), num), ("c", OneHotEncoder(handle_unknown="ignore"), cat)])
logit = Pipeline([("p", pre), ("m", LogisticRegression(max_iter=2000, C=1.0))]).fit(tr[num + cat], tr.churned)
gb = Pipeline([("p", pre), ("m", CalibratedClassifierCV(HistGradientBoostingClassifier(max_depth=4, learning_rate=0.06, max_iter=250, random_state=0),
                                                      method="isotonic", cv=3))]).fit(tr[num + cat], tr.churned)
raw_gb = Pipeline([("p", pre), ("m", HistGradientBoostingClassifier(max_depth=4, learning_rate=0.06, max_iter=250, random_state=0))]).fit(tr[num + cat], tr.churned)
base = te.churned.mean(); R["base_churn_rate_test"] = base
def top_decile_lift(y, s):
    k = len(y) // 10; idx = np.argsort(-s)[:k]; return y[idx].mean() / y.mean()
M = {}
for name, mdl in [("logistic", logit), ("gbm_uncalibrated", raw_gb), ("gbm_calibrated", gb)]:
    s = mdl.predict_proba(te[num + cat])[:, 1]
    M[name] = {"auc": roc_auc_score(te.churned, s), "pr_auc": average_precision_score(te.churned, s),
               "brier": brier_score_loss(te.churned, s), "top_decile_lift": top_decile_lift(te.churned.values, s)}
R["models"] = M
best = max(["logistic", "gbm_calibrated"], key=lambda k: M[k]["top_decile_lift"])
mdl = {"logistic": logit, "gbm_calibrated": gb}[best]; R["selected_model"] = best
te = te.assign(score=mdl.predict_proba(te[num + cat])[:, 1])

# ---- 3. Cost vs value ----
OFFER_COST, SAVE_RATE, MONTHS = 600, 0.25, 12     # Rs per offer, % of would-be churners retained, revenue horizon
te = te.sort_values("score", ascending=False).reset_index(drop=True)
scale = len(df) / len(te); rows = []
for pct in range(1, 101):
    k = int(len(te) * pct / 100); t = te.iloc[:k]
    saved = (t.churned * t.monthly_charges * MONTHS * SAVE_RATE).sum() * scale
    cost = k * OFFER_COST * scale
    rows.append({"target_pct": pct, "customers_targeted": int(k * scale), "churners_reached": int(t.churned.sum() * scale),
                 "revenue_saved": saved, "offer_cost": cost, "net_value": saved - cost, "roi": (saved - cost) / cost})
cv = pd.DataFrame(rows); b = cv.loc[cv.net_value.idxmax()]
R["assumptions"] = {"offer_cost_rs": OFFER_COST, "save_rate": SAVE_RATE, "revenue_horizon_months": MONTHS}
R["best_target_pct"] = int(b.target_pct)
R["at_best"] = {k: float(b[k]) for k in ["customers_targeted", "churners_reached", "revenue_saved", "offer_cost", "net_value", "roi"]}
R["at_top10pct"] = {k: float(cv.loc[9, k]) for k in ["revenue_saved", "offer_cost", "net_value", "roi"]}
cv.to_csv("outputs/targeting_curve.csv", index=False)

# ---- 4. Drift monitoring (PSI): train baseline vs newest signup cohorts ----
def psi(a, b, bins=10):
    q = np.unique(np.quantile(a, np.linspace(0, 1, bins + 1))); q[0], q[-1] = -np.inf, np.inf
    pa = np.histogram(a, q)[0] / len(a); pb = np.histogram(b, q)[0] / len(b)
    pa, pb = np.clip(pa, 1e-4, None), np.clip(pb, 1e-4, None); return float(np.sum((pb - pa) * np.log(pb / pa)))
mon = df[df.signup_date >= "2024-01-01"]; ref = df[df.signup_date < "2024-01-01"]
sc = lambda d: mdl.predict_proba(d[num + cat])[:, 1]
drift = {"score_psi": psi(sc(ref), sc(mon))}
for c in ["monthly_charges", "avg_monthly_gb", "support_tickets_90d", "late_payments_12m", "age"]:
    drift[c] = psi(ref[c].values.astype(float), mon[c].values.astype(float))
cr = pd.crosstab(df.signup_date >= "2024-01-01", df.internet_service, normalize="index")
drift["fiber_share_ref_vs_mon"] = [float(cr.loc[False, "Fiber"]), float(cr.loc[True, "Fiber"])]
drift["rule"] = "PSI <0.10 stable, 0.10-0.25 investigate, >0.25 retrain"
R["drift"] = drift

# ---- 5. Outputs: scores for Power BI + charts ----
df["churn_probability"] = sc(df)
df["risk_decile"] = 10 - pd.qcut(df.churn_probability.rank(method="first"), 10, labels=False)
df[["customer_id", "churn_probability", "risk_decile"]].to_sql("churn_scores", con, if_exists="replace", index=False)
fig, ax = plt.subplots(1, 3, figsize=(15, 4))
for name, mm in [("logistic", logit), ("gbm_raw", raw_gb), ("gbm_calibrated", gb)]:
    s = mm.predict_proba(te[num + cat])[:, 1]; f, m = calibration_curve(te.churned, s, n_bins=10, strategy="quantile"); ax[0].plot(m, f, "o-", label=name)
ax[0].plot([0, 1], [0, 1], "k--"); ax[0].legend(); ax[0].set_title("Calibration (reliability)")
dec = te.assign(d=pd.qcut(te.score.rank(method="first", ascending=False), 10, labels=range(1, 11))).groupby("d", observed=True).churned.mean() / base
ax[1].bar(dec.index.astype(int), dec.values); ax[1].axhline(1, c="k", ls="--"); ax[1].set_title("Lift by risk decile (1 = riskiest)")
ax[2].plot(cv.target_pct, cv.net_value / 1e5); ax[2].axvline(b.target_pct, c="r", ls="--"); ax[2].set_title("Net value (Rs lakh) vs % targeted")
plt.tight_layout(); plt.savefig("outputs/churn_charts.png", dpi=130)
json.dump(R, open("outputs/results.json", "w"), indent=2, default=float)
print(json.dumps(R, indent=1, default=float))
