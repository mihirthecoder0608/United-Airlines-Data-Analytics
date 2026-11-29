# Project : Airline Operations & Customer Analytics (United Airlines, 2025)
# Author  : Mihir Mishra
# Note    : Code drafted with AI assistance (Claude, Anthropic); run, checked and presented by the author.

"""
Phase 4, Step 1: Create PRACTICE loyalty-customer data and link it to REAL United flights.

IMPORTANT (say this in the interview): airlines do not publish loyalty or promotion data.
 - REAL: the flights each customer is linked to (real 2025 United flights, real delays and cancellations).
 - ASSUMED: how customers behave afterwards (who books again, how much a promotion helps). We set these rules
   ourselves (see ASSUMPTIONS below), so this project shows the METHOD, not how real United customers behave.

The design is a standard marketing A/B test:
 - Each member flew one trip in Jul-Sep 2025 (a real United flight).
 - After the trip, a RANDOM half got a promotion email (treatment); the other half did not (control).
 - We record whether the member booked a new flight in the next 90 days.

How to run (Windows):
  1. Save this file inside  C:\\Aviation_Project
  2. Open that folder in File Explorer, click the address bar, type  cmd  and press Enter
  3. python 03_make_loyalty_data.py
Files are saved to  C:\\Aviation_Project\\loyalty
"""
import glob, os, sys
import numpy as np
import pandas as pd

ROOT = sys.argv[1] if len(sys.argv) > 1 else r"C:\Aviation_Project"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "loyalty")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(2025)        # fixed seed: you get exactly the same data as the guide
N = 50_000

# ---------------------------------------------------------------- ASSUMPTIONS (we choose these)
TIERS = ["Basic", "Silver", "Gold", "Platinum", "Elite"]
TIER_SHARE = [0.60, 0.20, 0.12, 0.06, 0.02]                       # share of members in each tier
BASE_BOOKING = {"Basic": 0.18, "Silver": 0.30, "Gold": 0.42, "Platinum": 0.55, "Elite": 0.68}  # chance of booking again, no promo, smooth trip
DELAY_EFFECT = {"On time": 1.00, "15-59 min late": 0.92, "60+ min late": 0.75, "Cancelled": 0.60}  # multiplies the ODDS of booking
PROMO_EFFECT = {"On time": 1.25, "15-59 min late": 1.35, "60+ min late": 1.70, "Cancelled": 1.80}  # promo lifts odds more for upset customers
TENURE_EFFECT = 0.03                                               # each year of membership adds a little loyalty (log-odds)
PROMO_SHARE = 0.50                                                 # half of members randomly get the promotion

# ---------------------------------------------------------------- 1. REAL FLIGHTS (United, Jul-Sep 2025)
files = sorted(glob.glob(os.path.join(ROOT, "**", "T_ONTIME_REPORTING.csv"), recursive=True)
               + glob.glob(os.path.join(ROOT, "**", "flights_2025_*.csv"), recursive=True))
files = [f for f in files if os.sep + "outputs" + os.sep not in f and os.sep + "loyalty" + os.sep not in f]
if not files:
    sys.exit("No flight files found under " + ROOT)
cols = ["MONTH", "FL_DATE", "OP_UNIQUE_CARRIER", "ORIGIN", "DEST", "ARR_DELAY", "CANCELLED", "DIVERTED"]
parts = []
for f in files:
    d = pd.read_csv(f, usecols=cols)
    d = d[(d.OP_UNIQUE_CARRIER == "UA") & d.MONTH.between(7, 9) & (d.DIVERTED == 0)]
    parts.append(d)
flights = pd.concat(parts, ignore_index=True)
print(f"Real United flights available (Jul-Sep, not diverted): {len(flights):,}")

# ---------------------------------------------------------------- 2. MEMBERS AND THEIR TRIP
members = pd.DataFrame({
    "member_id": np.arange(100001, 100001 + N),
    "tier": rng.choice(TIERS, N, p=TIER_SHARE),
    "tenure_years": rng.integers(0, 16, N)})
pick = rng.integers(0, len(flights), N)                            # each member gets one real flight at random
t = flights.iloc[pick].reset_index(drop=True)
trips = pd.DataFrame({
    "member_id": members.member_id,
    "trip_date": pd.to_datetime(t.FL_DATE, format="%m/%d/%Y %I:%M:%S %p").dt.date,
    "origin": t.ORIGIN, "dest": t.DEST,
    "arrival_delay_min": t.ARR_DELAY, "cancelled": t.CANCELLED.astype(int)})
def group(row_delay, row_cancel):
    if row_cancel == 1: return "Cancelled"
    if row_delay >= 60: return "60+ min late"
    if row_delay >= 15: return "15-59 min late"
    return "On time"
trips["delay_group"] = [group(d, c) for d, c in zip(trips.arrival_delay_min.fillna(0), trips.cancelled)]

# ---------------------------------------------------------------- 3. PROMOTION (random) AND OUTCOME (assumed behaviour)
promo = rng.random(N) < PROMO_SHARE
base = members.tier.map(BASE_BOOKING).values
logit = (np.log(base / (1 - base))
         + np.log(trips.delay_group.map(DELAY_EFFECT).values)
         + promo * np.log(trips.delay_group.map(PROMO_EFFECT).values)
         + TENURE_EFFECT * members.tenure_years.values)
p_book = 1 / (1 + np.exp(-logit))
booked = rng.random(N) < p_book
results = pd.DataFrame({"member_id": members.member_id, "promo_sent": promo.astype(int), "booked_next_90d": booked.astype(int)})

# ---------------------------------------------------------------- 4. SAVE
members.to_csv(os.path.join(OUT, "loyalty_members.csv"), index=False)
trips.to_csv(os.path.join(OUT, "loyalty_trips.csv"), index=False)
results.to_csv(os.path.join(OUT, "loyalty_promo_results.csv"), index=False)
full = members.merge(trips, on="member_id").merge(results, on="member_id")
full.to_csv(os.path.join(OUT, "loyalty_analysis_ready.csv"), index=False)
with open(os.path.join(OUT, "README_assumptions.txt"), "w", encoding="utf-8") as fh:
    fh.write("PRACTICE DATA. Flights are real (United 2025). Customer behaviour is ASSUMED.\n")
    fh.write(f"Members: {N:,}; tiers {TIER_SHARE}; promo sent to {PROMO_SHARE:.0%} at random.\n")
    fh.write(f"Base booking chance by tier: {BASE_BOOKING}\nDelay effect on odds: {DELAY_EFFECT}\n")
    fh.write(f"Promo effect on odds: {PROMO_EFFECT}\nTenure effect per year (log-odds): {TENURE_EFFECT}\n")

# ---------------------------------------------------------------- 5. QUICK LOOK (not the formal analysis yet)
def pct(s): return (s.mean() * 100).round(1)
print(f"\nMembers created: {N:,}  |  files saved to {OUT}\n")
print("A. MEMBERS BY TIER (%)")
print((full.tier.value_counts(normalize=True).reindex(TIERS) * 100).round(1).to_string())
print("\nB. HOW DID THEIR TRIP GO? (real United flights, % of members)")
order = ["On time", "15-59 min late", "60+ min late", "Cancelled"]
print((full.delay_group.value_counts(normalize=True).reindex(order) * 100).round(1).to_string())
print("\nC. BOOKED AGAIN WITHIN 90 DAYS, BY TIER (%)")
print(full.groupby("tier").booked_next_90d.apply(pct).reindex(TIERS).to_string())
print("\nD. BOOKED AGAIN BY TRIP EXPERIENCE (members who got NO promotion), %")
print(full[full.promo_sent == 0].groupby("delay_group").booked_next_90d.apply(pct).reindex(order).to_string())
print("\nE. DID THE PROMOTION WORK? Booked again (%)")
g = full.groupby(["delay_group", "promo_sent"]).booked_next_90d.mean().unstack() * 100
g.columns = ["no_promo", "promo"]; g["extra_bookings_per_100"] = g.promo - g.no_promo
overall = full.groupby("promo_sent").booked_next_90d.mean() * 100
print(g.reindex(order).round(1).to_string())
print(f"   All members: no promo {overall[0]:.1f}%  |  promo {overall[1]:.1f}%  |  difference {overall[1]-overall[0]:.1f} points")
print("\nReminder: customer behaviour here is ASSUMED, so these results show the method, not real United customers.")
