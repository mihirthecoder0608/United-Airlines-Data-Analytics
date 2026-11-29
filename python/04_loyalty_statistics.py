# Project : Airline Operations & Customer Analytics (United Airlines, 2025)
# Author  : Mihir Mishra
# Note    : Code drafted with AI assistance (Claude, Anthropic); run, checked and presented by the author.

"""
Phase 4, Step 3 (Python version): Statistical analysis of the loyalty data.
PRACTICE data: flights are real, customer behaviour is assumed.

Question: are the differences we saw REAL, or could luck explain them?

How to run (Windows):
  1. Save this file inside  C:\\Aviation_Project
  2. Command window in that folder (File Explorer address bar > type cmd > Enter)
  3. pip install pandas numpy scipy statsmodels
  4. python 04_loyalty_statistics.py
Results print on screen and are saved to  C:\\Aviation_Project\\loyalty\\python_stats_results.txt
"""
import os, sys
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, chi2
from statsmodels.stats.proportion import confint_proportions_2indep
import statsmodels.formula.api as smf

folder = sys.argv[1] if len(sys.argv) > 1 else r"C:\Aviation_Project\loyalty"
d = pd.read_csv(os.path.join(folder, "loyalty_analysis_ready.csv"))
ORDER = ["On time", "15-59 min late", "60+ min late", "Cancelled"]
d["delay_group"] = pd.Categorical(d.delay_group, categories=ORDER)
d["tier"] = pd.Categorical(d.tier, categories=["Basic", "Silver", "Gold", "Platinum", "Elite"])
d["disrupted"] = d.delay_group.isin(["60+ min late", "Cancelled"])

lines = []
def say(s=""):
    print(s); lines.append(s)
def pfmt(p): return "< 0.0001" if p < 0.0001 else f"{p:.4f}"

say(f"LOYALTY STATISTICS in Python (practice data)  |  members: {len(d):,}")
say("How to read a p-value: below 0.05 means 'unlikely to be just luck'. Above 0.05 means 'we cannot rule out luck'.\n")

def compare(x1, n1, x2, n2, label1, label2):
    """Compare two booking rates: difference, 95% range, p-value, plain verdict."""
    low, high = confint_proportions_2indep(x1, n1, x2, n2, method="wald")
    p = chi2_contingency([[x1, n1 - x1], [x2, n2 - x2]], correction=True)[1]
    say(f"   {label1}: {100*x1/n1:.1f}% (n={n1:,})   |   {label2}: {100*x2/n2:.1f}% (n={n2:,})")
    say(f"   Difference: {100*(x1/n1 - x2/n2):+.1f} points   95% range: {100*low:+.1f} to {100*high:+.1f}   p-value: {pfmt(p)}")
    say("   Verdict: " + ("REAL difference (unlikely to be luck)" if p < 0.05 else "cannot rule out luck") + "\n")

# ------------------------------------------------------------------ TEST 1
say("TEST 1. DO BAD TRIPS REDUCE BOOKING AGAIN?  (members with NO promotion)")
np_ = d[d.promo_sent == 0]
rate = (np_.groupby("delay_group", observed=True).booked_next_90d.mean() * 100).round(1)
say("   Booked again %: " + ", ".join(f"{k}: {v}" for k, v in rate.items()))
tab = pd.crosstab(np_.delay_group, np_.booked_next_90d)
p = chi2_contingency(tab)[1]
say(f"   Do the four trip groups differ overall? chi-square p-value: {pfmt(p)} -> {'REAL' if p < 0.05 else 'cannot rule out luck'}\n")
say("   Disrupted trip (60+ min late or cancelled) vs everyone else:")
a, b = np_[np_.disrupted], np_[~np_.disrupted]
compare(a.booked_next_90d.sum(), len(a), b.booked_next_90d.sum(), len(b), "Disrupted", "Not disrupted")
say("   Cancelled only vs on time:")
a, b = np_[np_.delay_group == "Cancelled"], np_[np_.delay_group == "On time"]
compare(a.booked_next_90d.sum(), len(a), b.booked_next_90d.sum(), len(b), "Cancelled", "On time")

# ------------------------------------------------------------------ TEST 2
say("TEST 2. DOES THE PROMOTION WORK?  (random half got it, so this is a fair A/B test)")
a, b = d[d.promo_sent == 1], d[d.promo_sent == 0]
compare(a.booked_next_90d.sum(), len(a), b.booked_next_90d.sum(), len(b), "With promo", "No promo")

# ------------------------------------------------------------------ TEST 3
say("TEST 3. DOES THE PROMOTION WORK BETTER FOR DISRUPTED CUSTOMERS?")
for g in ORDER:
    s = d[d.delay_group == g]
    a, b = s[s.promo_sent == 1], s[s.promo_sent == 0]
    say(f"   Trip experience: {g}")
    compare(a.booked_next_90d.sum(), len(a), b.booked_next_90d.sum(), len(b), "With promo", "No promo")

m0 = smf.logit("booked_next_90d ~ C(tier) + tenure_years + C(delay_group) + promo_sent", d).fit(disp=0)
m1 = smf.logit("booked_next_90d ~ C(tier) + tenure_years + C(delay_group) * promo_sent", d).fit(disp=0)
lr = 2 * (m1.llf - m0.llf); p_int = chi2.sf(lr, m1.df_model - m0.df_model)
say(f"   Is the promotion's effect DIFFERENT across trip experiences? p-value: {p_int:.4f} -> "
    + ("REAL (promotion works differently for disrupted customers)" if p_int < 0.05
       else "cannot rule out luck (effect may be the same for everyone)") + "\n")

# ------------------------------------------------------------------ TEST 4
say("TEST 4. LOGISTIC REGRESSION: all clues together (odds ratios)")
say("   Odds ratio 1.00 = no effect.  Above 1 = more likely to book again.  Below 1 = less likely.\n")
ci = np.exp(m1.conf_int())
res = pd.DataFrame({"OddsRatio": np.exp(m1.params), "Low95": ci[0], "High95": ci[1], "p_value": m1.pvalues}).drop("Intercept")
def clean(n):
    n = n.replace("C(tier)[T.", "tier").replace("C(delay_group)[T.", "delay ").replace("]", "")
    return n.replace(":promo_sent", " x promo").replace("promo_sent:", "promo x ")
res.index = [clean(i) for i in res.index]
say(res.round(2).assign(p_value=res.p_value.round(4)).to_string())
say("\nREALITY CHECK: we BUILT this data, so we know the true odds ratios we put in:")
say("   Tier vs Basic: Silver 1.95, Gold 3.30, Platinum 5.57, Elite 9.68 | each year of membership 1.03")
say("   Trip effect: 15-59 late 0.92, 60+ late 0.75, Cancelled 0.60 | promo (on-time customers) 1.25")
say("   Extra promo effect for disrupted: 15-59 1.08, 60+ 1.36, Cancelled 1.44")
say("   If the estimates above are close to these, our method works. (Real data would have no known answer.)")

with open(os.path.join(folder, "python_stats_results.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("\nSaved to", os.path.join(folder, "python_stats_results.txt"))
