# Project : Airline Operations & Customer Analytics (United Airlines, 2025)
# Author  : Mihir Mishra
# Note    : Code drafted with AI assistance (Claude, Anthropic); run, checked and presented by the author.

"""
Phase 2: Delay prediction model for United flights.

Question: can we tell, BEFORE a flight leaves, that it is likely to arrive 15+ minutes late?
We build two models to show two business uses:
  Model A "Planning model": only information known days ahead (month, weekday, hour, route, distance)
  Model B "Day-of model":   Model A + how United's earlier flights are doing TODAY (the domino signal)

How to run (Windows), after the earlier steps:
  1. Save this file inside  C:\\Aviation_Project
  2. Open that folder in File Explorer, click the address bar, type  cmd  and press Enter
  3. pip install scikit-learn pandas numpy matplotlib
  4. python 02_delay_model.py
Results are printed and saved in  C:\\Aviation_Project\\outputs
"""
import glob, os, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, accuracy_score
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.inspection import permutation_importance

ROOT = sys.argv[1] if len(sys.argv) > 1 else r"C:\Aviation_Project"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "outputs")
os.makedirs(OUT, exist_ok=True)
lines = []
def say(s=""):
    print(s); lines.append(s)

# ------------------------------------------------------------ 1. LOAD United flights
files = sorted(glob.glob(os.path.join(ROOT, "**", "T_ONTIME_REPORTING.csv"), recursive=True)
               + glob.glob(os.path.join(ROOT, "**", "flights_2025_*.csv"), recursive=True))
files = [f for f in files if os.sep + "outputs" + os.sep not in f]
if not files:
    sys.exit("No flight files found under " + ROOT)
cols = ["MONTH", "DAY_OF_WEEK", "FL_DATE", "OP_UNIQUE_CARRIER", "ORIGIN", "DEST", "CRS_DEP_TIME",
        "DEP_DELAY", "ARR_DEL15", "CANCELLED", "DIVERTED", "DISTANCE"]
parts = []
for f in files:
    d = pd.read_csv(f, usecols=cols)
    parts.append(d[d.OP_UNIQUE_CARRIER == "UA"])
ua = pd.concat(parts, ignore_index=True)
ua["dep_hour"] = (ua.CRS_DEP_TIME // 100).clip(upper=23)
ua["date"] = pd.to_datetime(ua.FL_DATE, format="%m/%d/%Y %I:%M:%S %p")

# ------------------------------------------------------------ 2. DAY-OF "domino" SIGNAL
# For each flight, look at United flights that were scheduled at least 3 hours EARLIER the same day
# (so their results are already known when this flight is about to leave):
#   - origin_delay_so_far : average departure delay at the same airport
#   - network_delay_so_far: average departure delay across all United flights
dep = ua[ua.DEP_DELAY.notna()]
h_org = dep.groupby(["date", "ORIGIN", "dep_hour"]).DEP_DELAY.agg(s="sum", n="count").reset_index()
h_net = dep.groupby(["date", "dep_hour"]).DEP_DELAY.agg(s="sum", n="count").reset_index()
grid = pd.MultiIndex.from_product([sorted(ua.date.unique()), range(24)], names=["date", "dep_hour"])
net = h_net.set_index(["date", "dep_hour"]).reindex(grid, fill_value=0)
net["cs"] = net.groupby(level="date").s.cumsum(); net["cn"] = net.groupby(level="date").n.cumsum()
net["network_delay_so_far"] = (net.cs / net.cn.replace(0, np.nan))
net = net.reset_index()[["date", "dep_hour", "network_delay_so_far"]]
net["dep_hour"] = net.dep_hour + 3                        # value known at (hour - 3) is used by flights at hour
ua = ua.merge(net, on=["date", "dep_hour"], how="left")

origins = sorted(ua.ORIGIN.unique())
grid_o = pd.MultiIndex.from_product([origins, sorted(ua.date.unique()), range(24)], names=["ORIGIN", "date", "dep_hour"])
org = h_org.set_index(["ORIGIN", "date", "dep_hour"]).reindex(grid_o, fill_value=0)
org["cs"] = org.groupby(level=["ORIGIN", "date"]).s.cumsum()
org["cn"] = org.groupby(level=["ORIGIN", "date"]).n.cumsum()
org["origin_delay_so_far"] = org.cs / org.cn.replace(0, np.nan)
org = org.reset_index()[["ORIGIN", "date", "dep_hour", "origin_delay_so_far"]]
org["dep_hour"] = org.dep_hour + 3                        # known at (hour - 3), used by flights at hour
ua = ua.merge(org, on=["ORIGIN", "date", "dep_hour"], how="left")
# (merge key is dep_hour = hour of the flight; the +3 shift above means "known by 3 hours earlier")
ua["origin_delay_so_far"] = ua.origin_delay_so_far.fillna(0)     # early morning: nothing known yet
ua["network_delay_so_far"] = ua.network_delay_so_far.fillna(0)

# ------------------------------------------------------------ 3. DATASET + SPLIT
data = ua[(ua.CANCELLED == 0) & (ua.DIVERTED == 0) & ua.ARR_DEL15.notna()].copy()
data["late"] = data.ARR_DEL15.astype(int)
train, test = data[data.MONTH <= 9], data[data.MONTH >= 10]
y_tr, y_te = train.late, test.late
say("PHASE 2: DELAY PREDICTION MODEL (United flights)")
say(f"Flights used: {len(data):,}  |  Train (Jan-Sep): {len(train):,}  |  Test (Oct-Dec, never seen): {len(test):,}")
say(f"Late flights (15+ min): train {y_tr.mean()*100:.1f}%  test {y_te.mean()*100:.1f}%")
say(f"Baseline: guessing 'nobody is late' is right {(1-y_te.mean())*100:.1f}% of the time but catches 0 late flights\n")

PLAN = ["MONTH", "DAY_OF_WEEK", "dep_hour", "ORIGIN", "DEST", "DISTANCE"]
DAYOF = PLAN + ["origin_delay_so_far", "network_delay_so_far"]
airports = pd.CategoricalDtype(sorted(set(data.ORIGIN) | set(data.DEST)))

def prep(frame, feats):
    X = frame[feats].copy()
    X["ORIGIN"] = X.ORIGIN.astype(airports); X["DEST"] = X.DEST.astype(airports)
    return X

def evaluate(name, p, top_share=0.20):
    k = int(len(p) * top_share); order = np.argsort(-p)[:k]
    caught = y_te.values[order].sum() / y_te.sum() * 100
    prec = y_te.values[order].mean() * 100
    say(f"{name:<34} AUC {roc_auc_score(y_te, p):.3f} | flag riskiest {int(top_share*100)}% of flights: "
        f"{prec:.0f}% of flagged are really late, catches {caught:.0f}% of all late flights")

# ------------------------------------------------------------ 4. MODELS
results = {}
def fit_gb(feats):
    gb = HistGradientBoostingClassifier(max_iter=250, learning_rate=0.08, max_depth=6,
                                        categorical_features="from_dtype", random_state=42)
    gb.fit(prep(train, feats), y_tr)
    return gb

# Logistic regression (simple, explainable) on the planning features
cat = ["MONTH", "DAY_OF_WEEK", "dep_hour", "ORIGIN", "DEST"]
pre = ColumnTransformer([("c", OneHotEncoder(handle_unknown="ignore", min_frequency=50), cat),
                         ("n", StandardScaler(), ["DISTANCE"])])
logit = Pipeline([("pre", pre), ("m", LogisticRegression(max_iter=1000, C=0.5))]).fit(train[PLAN], y_tr)
p_lr = logit.predict_proba(test[PLAN])[:, 1]

gbA = fit_gb(PLAN); p_a = gbA.predict_proba(prep(test, PLAN))[:, 1]
gbB = fit_gb(DAYOF); p_b = gbB.predict_proba(prep(test, DAYOF))[:, 1]

say("RESULTS ON UNSEEN OCT-DEC FLIGHTS (random guessing gives AUC 0.500; a perfect model gives 1.000)")
evaluate("Logistic regression (planning)", p_lr)
evaluate("Gradient boosting A (planning)", p_a)
evaluate("Gradient boosting B (day-of)", p_b)
say("")

# Calibration view: does a higher predicted risk really mean more late flights?
t = pd.DataFrame({"p": p_b, "late": y_te.values})
t["risk_band"] = pd.qcut(t.p, 5, labels=["1 lowest", "2", "3", "4", "5 highest"])
band = t.groupby("risk_band", observed=True).agg(flights=("late", "size"), actually_late_pct=("late", "mean"))
band["actually_late_pct"] *= 100
say("DAY-OF MODEL: flights split into 5 equal risk bands (predicted by the model)")
say(band.round(1).to_string()); say("")

# What does the day-of model rely on?
samp = prep(test, DAYOF).sample(30000, random_state=1)
pi = permutation_importance(gbB, samp, y_te.loc[samp.index], scoring="roc_auc", n_repeats=3, random_state=1)
imp = pd.Series(pi.importances_mean, index=DAYOF).sort_values(ascending=False)
say("WHAT THE DAY-OF MODEL RELIES ON (drop in AUC when that column is scrambled; bigger = more important)")
say("\n".join(f"  {k:<22}{v:.4f}" for k, v in imp.items())); say("")
say("Limits: no weather, aircraft-rotation or crew data. 'Earlier flights' assumes results are known 3 hours ahead.")
say("Late-flight rate by band should rise steadily from band 1 to 5: that is the model working.")

# ------------------------------------------------------------ 5. CHART + FILES
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.bar(band.index.astype(str), band.actually_late_pct, color=["#9aa5b1"] * 4 + ["#e07b39"])
for i, v in enumerate(band.actually_late_pct): ax.text(i, v + 0.8, f"{v:.0f}%", ha="center", fontsize=10)
ax.set_xlabel("Risk band predicted by the day-of model"); ax.set_ylabel("Flights that were actually late (%)")
ax.set_title("The higher the predicted risk, the more flights really arrive late")
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "model_risk_bands.png"), dpi=160); plt.close(fig)
imp.rename("auc_drop").reset_index().rename(columns={"index": "feature"}).round(4).to_csv(
    os.path.join(OUT, "model_feature_importance.csv"), index=False)
with open(os.path.join(OUT, "model_results.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("\nDone. Files saved in", OUT)
