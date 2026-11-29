# Project : Airline Operations & Customer Analytics (United Airlines, 2025)
# Author  : Mihir Mishra
# Note    : Code drafted with AI assistance (Claude, Anthropic); run, checked and presented by the author.

"""
Step 9: Python exploratory analysis - how are United's delays SPREAD OUT?
SQL gave us averages and rankings. Averages hide extremes, so here we look at the whole distribution.

How to run (Windows):
  1. Save this file inside  C:\\Aviation_Project
  2. Open that folder in File Explorer, click the address bar, type  cmd  and press Enter
  3. Run:   pip install pandas matplotlib
  4. Run:   python 01_eda_delay_spread.py
Charts and the printed results are saved to  C:\\Aviation_Project\\outputs
"""
import glob, os, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = sys.argv[1] if len(sys.argv) > 1 else r"C:\Aviation_Project"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "outputs")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- 1. LOAD (United flights only)
files = sorted(glob.glob(os.path.join(ROOT, "**", "T_ONTIME_REPORTING.csv"), recursive=True)
               + glob.glob(os.path.join(ROOT, "**", "flights_2025_*.csv"), recursive=True))
files = [f for f in files if os.sep + "outputs" + os.sep not in f]
if not files:
    sys.exit("No flight files found under " + ROOT)
cols = ["MONTH", "OP_UNIQUE_CARRIER", "ORIGIN", "DEST", "ARR_DELAY", "ARR_DEL15", "CANCELLED", "DIVERTED"]
parts = []
for f in files:
    d = pd.read_csv(f, usecols=cols)
    parts.append(d[d.OP_UNIQUE_CARRIER == "UA"])          # keep United only: saves memory
ua_all = pd.concat(parts, ignore_index=True)
ua = ua_all[(ua_all.CANCELLED == 0) & (ua_all.DIVERTED == 0) & ua_all.ARR_DELAY.notna()].copy()
print(f"Files read: {len(files)}")
print(f"United flights: {len(ua_all):,} | completed (used below): {len(ua):,}\n")

lines = []
def say(s=""):
    print(s); lines.append(s)

# ---------------------------------------------------------------- 2. THE SPREAD
x = ua.ARR_DELAY
say("A. WHAT DOES A TYPICAL FLIGHT LOOK LIKE? (arrival delay in minutes; negative = early)")
say(f"   Average (mean): {x.mean():.1f}   Median (middle flight): {x.median():.1f}")
for p in (10, 25, 75, 90, 95, 99):
    say(f"   {p}% of flights arrived by: {np.percentile(x, p):6.1f} min")
say(f"   Worst single flight: {x.max():.0f} min ({x.max()/60:.1f} hours)\n")

# ---------------------------------------------------------------- 3. DELAY BUCKETS
bins = [-1e9, 0, 14, 59, 179, 1e9]
labels = ["Early / on schedule", "1-14 min late", "15-59 min late", "60-179 min late", "180+ min late"]
ua["bucket"] = pd.cut(x, bins=bins, labels=labels)
pos = x.clip(lower=0)                                       # delay minutes only (early arrivals = 0)
tab = ua.groupby("bucket", observed=True).agg(flights=("ARR_DELAY", "size"))
tab["share_of_flights_pct"] = tab.flights / tab.flights.sum() * 100
tab["delay_minutes"] = pos.groupby(ua.bucket, observed=True).sum()
tab["share_of_delay_minutes_pct"] = tab.delay_minutes / tab.delay_minutes.sum() * 100
say("B. DELAY BUCKETS: share of flights vs share of all delay minutes")
say(tab.round(1).to_string())
say("")

late60 = x >= 60
say("C. HOW CONCENTRATED IS THE PAIN?")
say(f"   Flights 60+ min late: {late60.mean()*100:.1f}% of flights, but {pos[late60].sum()/pos.sum()*100:.1f}% of all delay minutes")
cut = np.percentile(x, 90)
say(f"   The worst 10% of flights (arriving {cut:.0f}+ min late) produce {pos[x >= cut].sum()/pos.sum()*100:.1f}% of all delay minutes")
say(f"   Flights that are 'late' by the official rule (15+ min): {(x >= 15).mean()*100:.1f}%\n")

# ---------------------------------------------------------------- 4. BY HUB: typical vs bad
hubs = ["DEN", "ORD", "IAH", "EWR", "SFO", "LAX"]
h = ua[ua.ORIGIN.isin(hubs)].groupby("ORIGIN").ARR_DELAY.agg(
    flights="size", median="median", p90=lambda s: np.percentile(s, 90), pct_60plus=lambda s: (s >= 60).mean() * 100)
say("D. BY HUB (flights departing each hub): median vs the bad tail")
say(h.sort_values("p90", ascending=False).round(1).to_string())
h.round(2).reset_index().to_csv(os.path.join(OUT, "eda_hub_spread.csv"), index=False)
tab.round(2).reset_index().to_csv(os.path.join(OUT, "eda_delay_buckets.csv"), index=False)

# ---------------------------------------------------------------- 5. CHARTS
NAVY, ORANGE, GREY = "#1f3b73", "#e07b39", "#9aa5b1"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False})

fig, ax = plt.subplots(figsize=(9, 4.5))
ax.hist(x.clip(-60, 240), bins=100, color=NAVY)
ax.axvline(x.median(), color=ORANGE, lw=2, label=f"Median {x.median():.0f} min")
ax.axvline(x.mean(), color="black", lw=2, ls="--", label=f"Average {x.mean():.1f} min")
ax.axvline(15, color=GREY, lw=2, ls=":", label="15 min = officially 'late'")
ax.set_xlabel("Arrival delay (minutes; negative = early; clipped at -60 and 240)")
ax.set_ylabel("Number of flights"); ax.set_title("United 2025: most flights are on time or early, with a long tail of very late ones")
ax.legend(frameon=False); fig.tight_layout(); fig.savefig(os.path.join(OUT, "eda_delay_distribution.png"), dpi=160); plt.close(fig)

late_tab = tab.loc[labels[1:]]
fig, ax = plt.subplots(figsize=(9, 4.5)); xs = np.arange(len(late_tab)); w = 0.38
ax.bar(xs - w/2, late_tab.share_of_flights_pct, w, color=GREY, label="% of flights")
ax.bar(xs + w/2, late_tab.share_of_delay_minutes_pct, w, color=NAVY, label="% of delay minutes")
ax.set_xticks(xs); ax.set_xticklabels(late_tab.index); ax.set_ylabel("%")
ax.set_title("A few very late flights create a big share of the total delay"); ax.legend(frameon=False)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "eda_buckets_flights_vs_minutes.png"), dpi=160); plt.close(fig)

with open(os.path.join(OUT, "eda_results.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("\nDone. Files saved in", OUT)
