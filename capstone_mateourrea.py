"""
ISM2411 Capstone — Accounts Payable Ledger Analysis
Author: Mateo Urrea
Date:   12/6/27

Business Questions:
  1. Which vendors and payment terms get paid late most often, and by how much?
  2. Which departments spend the most, and on what?
  3. Does spending jump at the start or end of the year?
  4. How much money was put at risk by invoices entered twice, and where do
     credit memos (money vendors owe us back) cluster?

AI Disclosure: I used Claude (Anthropic) to write the cleaning, analysis and chart
  code, draft the PDF report and README, and draft my video script. I chose the
  dataset, reviewed the results, and recorded and presented the video myself.
"""

import os

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import seaborn as sns

# Run relative to this file, so the script works from any folder after a fresh download
os.chdir(os.path.dirname(os.path.abspath(__file__)))
os.makedirs("charts", exist_ok=True)

# Shared chart style: white background, light grid, consistent colors
sns.set_theme(style="whitegrid", font_scale=1.0)
ACCENT = "#257de0"     # blue: the bars the story is about
MUTED = "#b8b8b8"      # gray: everything else
WARN = "#f47230"       # orange: the "problem" highlight
CATEGORY_ORDER = ["Consulting", "Software", "Equipment", "Marketing",
                  "Travel", "Utilities", "Meals", "Office Supplies"]
CATEGORY_COLORS = dict(zip(CATEGORY_ORDER, ["#257de0", "#f47230", "#00b894", "#f2a600",
                                            "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]))


def money(x):
    """Format a dollar figure for printing: $1,234,567."""
    return f"${x:,.0f}"


# ── 1. LOAD ───────────────────────────────────────────────────
DATA_FILE = "data/capstone_accounting.csv"
df = pd.read_csv(DATA_FILE)
print("Raw shape:", df.shape)
print(df.head())
df.info()
print(df.isnull().sum())
print(df.describe())

# M13 INSPECTION NOTES — data quality issues observed before cleaning
#   - Column names have spaces and capitals ("Invoice Date", "Days To Pay").
#   - Invoice Date: 29 blanks, plus dates typed other ways ("03/27/2025",
#     "February 4 2025") and junk/impossible values ("TBD", "unknown",
#     "00/00/0000", "2025-13-01", "2025-02-30").
#   - Amount is text with "$" and "," ("$16,491.80"); 134 are negative
#     ("-$784.91") = credit memos, money the vendor owes us.
#   - Expense Category has 41 spellings of 8 categories: wrong case, leading
#     spaces, and two misspellings ("office suplies", "Sofware").
#   - Department: 103 blanks (text column). Days To Pay: 96 blanks (number column).
#   - 40 exact duplicate rows = the same invoice entered twice.
#   - describe() shows Days To Pay max = 9999 (3 rows): a placeholder, not a real
#     payment time. Mean 37.7 vs median 29 is pulled up by it.
#   - Vendor and Payment Terms are clean (16 vendors; Net 15 / 30 / 60 only).

# ── 2. CLEAN ──────────────────────────────────────────────────
# Document every decision with a comment explaining WHY.
raw = df.copy()   # keep an untouched copy so we can measure what cleaning removed

# Standardize column names: lower case, underscores instead of spaces
# Reason: lets us write df.invoice_date instead of df["Invoice Date"], and
# prevents bugs from stray capitals or spaces.
df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")

# Remove exact duplicate rows
# Reason: in a ledger, a duplicate row is the SAME invoice entered twice
# (all 40 share an invoice number with an earlier row). Keeping them would
# double-count spend. We measure them first: they are a finding (Q4).
dupes = df[df.duplicated()].copy()
df = df.drop_duplicates()
print(f"\nRemoved {len(dupes)} duplicate invoice entries")
assert df["invoice_number"].is_unique   # after dropping, each invoice appears once

# Fix amount: strip "$" and ",", convert to float. "-$45.00" becomes -45.0.
# Reason: money stored as text cannot be summed or averaged.
df["amount"] = (df["amount"].str.replace("$", "", regex=False)
                            .str.replace(",", "", regex=False)
                            .astype(float))
dupes["amount"] = dupes["amount"].str.replace(r"[$,]", "", regex=True).astype(float)

# Keep negative amounts, but flag them
# Reason: a negative amount is a credit memo (the vendor owes US money), not an
# error. Net spend must subtract credits, so we keep them. We exclude them only
# from the late-payment analysis, because we don't "pay" a credit memo.
df["is_credit"] = df["amount"] < 0

# Parse invoice_date
# Reason: dates stored as text can't be grouped by month. Most dates are
# YYYY-MM-DD, but some were typed as MM/DD/YYYY or "Month D YYYY". We parse each
# known format and keep the first that works, so real dates typed another way are
# rescued instead of thrown away. Junk ("TBD", "unknown", "00/00/0000") and
# impossible dates ("2025-13-01", "2025-02-30") become NaT (missing).
date_text = df["invoice_date"].str.strip()
df["invoice_date"] = (pd.to_datetime(date_text, format="%Y-%m-%d", errors="coerce")
                      .fillna(pd.to_datetime(date_text, format="%m/%d/%Y", errors="coerce"))
                      .fillna(pd.to_datetime(date_text, format="%B %d %Y", errors="coerce")))
bad_dates = df["invoice_date"].isna().sum()
print(f"Invoice dates still missing after parsing: {bad_dates}")

# Do NOT drop rows with a missing date
# Reason: the invoice is still real money owed to a real vendor. Dropping it would
# understate spend by department and vendor. These rows are left out ONLY of the
# month-by-month question (Q3), where a date is required.

# Fix category typos: case and spaces first, then the misspellings
# Reason: "travel", " Travel" and "TRAVEL" are the same category; left alone,
# groupby() would split one category into several and shrink each total.
df["expense_category"] = df["expense_category"].str.strip().str.title()
print(df["expense_category"].value_counts())      # shows the two misspellings left
df["expense_category"] = df["expense_category"].replace(
    {"Office Suplies": "Office Supplies", "Sofware": "Software"}
)
assert set(df["expense_category"]) == set(CATEGORY_ORDER)   # exactly the 8 on the card

# Fill blank department with "Unassigned"
# Reason: the invoice amount is still valid spend. Guessing a department would
# invent data, and dropping the row would lose real money, so we label it honestly.
df["department"] = df["department"].fillna("Unassigned")

# Remove the impossible days_to_pay value
# Reason: describe() shows 9999 days (27 years) on 3 rows. It is a placeholder
# someone typed, not a real payment time. We set it to missing rather than
# deleting the row, because the invoice amount is still good.
df.loc[df["days_to_pay"] == 9999, "days_to_pay"] = np.nan

# Leave blank days_to_pay as missing (do NOT fill with the median)
# Reason: Q1 asks whether an invoice was paid late. Filling a blank with the median
# (29 days) would make up an on-time/late answer we don't actually know. These
# ~2% of rows are left out of Q1 only.
print("Missing days_to_pay (incl. 3 former 9999s):", df["days_to_pay"].isna().sum())

print("Clean shape:", df.shape)

# ── 3. DERIVED COLUMNS ────────────────────────────────────────
# Terms as a number of days: "Net 30" -> 30
df["terms_days"] = df["payment_terms"].str.extract(r"(\d+)", expand=False).astype(int)
# Late = paid after the terms allow (the definition on the dataset card)
df["is_late"] = df["days_to_pay"] > df["terms_days"]
df["days_late"] = (df["days_to_pay"] - df["terms_days"]).clip(lower=0)
df["month"] = df["invoice_date"].dt.month
df["quarter"] = df["invoice_date"].dt.quarter

# ── 4. DESCRIPTIVE SUMMARY ───────────────────────────────────
print("\nDescriptive stats (clean):")
print(df.describe())
gross = df.loc[~df["is_credit"], "amount"].sum()
credits = df.loc[df["is_credit"], "amount"].sum()
net = df["amount"].sum()
print(f"\nGross invoiced {money(gross)}, credit memos {money(credits)}, net spend {money(net)}")
print(f"{len(df):,} invoices, {df['vendor'].nunique()} vendors, "
      f"{df['department'].nunique()} departments (incl. Unassigned)")

# ── 5. BUSINESS QUESTION 1 ────────────────────────────────────
# Q1: Which vendors and payment terms get paid late most often, and by how much?
# Use only real bills (amount > 0) with a known days_to_pay.
paid = df[(~df["is_credit"]) & df["days_to_pay"].notna()]
overall_late = paid["is_late"].mean()

by_terms = paid.groupby("payment_terms").agg(
    invoices=("is_late", "size"),
    late_rate=("is_late", "mean"),
    avg_days_to_pay=("days_to_pay", "mean"),
)
print("\nQ1 — Late rate by payment terms:")
print(by_terms.round(3))

by_vendor = (paid.groupby("vendor")
                 .agg(terms=("payment_terms", "first"),
                      invoices=("is_late", "size"),
                      late_rate=("is_late", "mean"),
                      avg_days_late=("days_late", "mean"))
                 .sort_values("late_rate", ascending=False))
print("\nQ1 — Late rate by vendor (each vendor has one set of terms):")
print(by_vendor.round(3))

net15_late = by_terms.loc["Net 15", "late_rate"]
other_late = paid.loc[paid["terms_days"] > 15, "is_late"].mean()
worst = by_vendor.index[0]
print(f"\nNet 15 invoices are late {net15_late:.0%} of the time vs {other_late:.0%} "
      f"for Net 30/60. {worst} is late {by_vendor.iloc[0]['late_rate']:.0%} of the time.")

# Chart 1: late rate by vendor, Net 15 vendors highlighted
fig, ax = plt.subplots(figsize=(9, 6.5))
plot_v = by_vendor.sort_values("late_rate")
colors = [WARN if t == "Net 15" else MUTED for t in plot_v["terms"]]
bars = ax.barh(plot_v.index, plot_v["late_rate"], color=colors, height=0.7)
for bar, (rate, terms) in zip(bars, zip(plot_v["late_rate"], plot_v["terms"])):
    ax.text(bar.get_width() + 0.008, bar.get_y() + bar.get_height() / 2,
            f"{rate:.0%}  ({terms})", va="center", fontsize=9, color="#333333",
            bbox=dict(facecolor="white", edgecolor="none", pad=1), zorder=3)
ax.axvline(overall_late, color="#666666", linestyle="--", linewidth=1, zorder=1)
ax.text(overall_late + 0.005, -0.9, f"All vendors: {overall_late:.0%}",
        fontsize=9, color="#333333")
ax.xaxis.set_major_formatter(mtick.PercentFormatter(1.0))
ax.set_xlim(0, 0.8)
ax.set_ylim(-1.3, len(plot_v) - 0.4)
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=WARN),
                   plt.Rectangle((0, 0), 1, 1, color=MUTED)],
          labels=["Net 15 terms", "Net 30 / Net 60 terms"], loc="lower right", frameon=False)
plt.title("Net 15 Vendors Are Paid Late Most Often", fontsize=13, fontweight="bold")
plt.xlabel("Share of invoices paid after the due date (%)")
plt.ylabel("Vendor")
ax.grid(axis="y", visible=False)
plt.tight_layout()
plt.savefig("charts/q1_late_rate_by_vendor.png", dpi=150, bbox_inches="tight")
plt.show()
plt.close()
# Finding: Net 15 invoices are paid late about half the time (51%) vs about 27% for
# Net 30/60; Suncoast Travel Group is late on 67% of invoices, an average of 13 days.

# ── 6. BUSINESS QUESTION 2 ────────────────────────────────────
# Q2: Which departments spend the most, and on what?
# Net spend (invoices minus credit memos) = what the department actually cost.
dept_cat = df.pivot_table(index="department", columns="expense_category",
                          values="amount", aggfunc="sum", fill_value=0)
dept_cat = dept_cat[CATEGORY_ORDER]
dept_total = dept_cat.sum(axis=1).sort_values(ascending=False)
dept_cat = dept_cat.loc[dept_total.index]
print("\nQ2 — Net spend by department:")
print((dept_total.map(money) + "  (" + (dept_total / net).map("{:.1%}".format) + ")").to_string())
print("\nQ2 — Top category in each department:")
top_cat = dept_cat.idxmax(axis=1)
top_share = dept_cat.max(axis=1) / dept_total
print(pd.DataFrame({"top_category": top_cat, "share_of_dept": top_share.round(3)}))

# Chart 2: stacked horizontal bars, department x category
fig, ax = plt.subplots(figsize=(10, 5.5))
plot_d = dept_cat.iloc[::-1] / 1e6          # largest on top; dollars in millions
left = np.zeros(len(plot_d))
for cat in CATEGORY_ORDER:
    ax.barh(plot_d.index, plot_d[cat], left=left, color=CATEGORY_COLORS[cat],
            label=cat, height=0.7, edgecolor="white", linewidth=1)
    left += plot_d[cat].values
for y, total in enumerate(plot_d.sum(axis=1)):
    ax.text(total + 0.08, y, f"${total:.1f}M", va="center", fontsize=9, color="#333333")
ax.set_xlim(0, plot_d.sum(axis=1).max() * 1.12)
ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _: f"${x:.0f}M"))
ax.legend(title="Expense category", bbox_to_anchor=(1.01, 1), loc="upper left", frameon=False)
plt.title("Net Spend by Department and Expense Category (2025)", fontsize=13, fontweight="bold")
plt.xlabel("Net spend (US$ millions, after credit memos)")
plt.ylabel("Department")
ax.grid(axis="y", visible=False)
plt.tight_layout()
plt.savefig("charts/q2_spend_by_department.png", dpi=150, bbox_inches="tight")
plt.show()
plt.close()
# Finding: IT is the biggest spender at $4.9M (24.5% of net spend), and 65% of that
# is Software; HR's $1.8M is 67% Consulting, the most concentrated department.

# ── 7. BUSINESS QUESTION 3 ────────────────────────────────────
# Q3: Does spending jump at the start or end of the year?
# Only rows with a valid invoice date; net spend per calendar month.
dated = df[df["invoice_date"].notna()]
monthly = dated.groupby("month")["amount"].sum()
monthly_avg = monthly.mean()
pct_vs_avg = monthly / monthly_avg - 1
print(f"\nQ3 — {len(df) - len(dated)} undated invoices excluded. Monthly net spend vs average:")
print(pd.DataFrame({"net_spend": monthly.map(money), "vs_avg": pct_vs_avg.map("{:+.0%}".format)}))
quarterly = dated.groupby("quarter")["amount"].sum()
print("Quarterly net spend:\n", quarterly.map(money))

# Chart 3: monthly bars with the average line; strongest months highlighted
month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
fig, ax = plt.subplots(figsize=(10, 5))
colors = [ACCENT if p > 0.10 else MUTED for p in pct_vs_avg]
ax.bar(month_names, monthly / 1e6, color=colors, width=0.7)
ax.axhline(monthly_avg / 1e6, color="#333333", linestyle="--", linewidth=1)
ax.text(5.5, monthly_avg / 1e6 + 0.04, f"Monthly average: ${monthly_avg / 1e6:.2f}M",
        ha="center", fontsize=9, color="#333333")
for i, (val, p) in enumerate(zip(monthly / 1e6, pct_vs_avg)):
    if p > 0.10:
        ax.text(i, val + 0.03, f"{p:+.0%}", ha="center", fontsize=9, color="#333333")
ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _: f"${x:.1f}M"))
plt.title("Monthly Net Spend vs. the 2025 Average", fontsize=13, fontweight="bold")
plt.xlabel("Invoice month (2025)")
plt.ylabel("Net spend (US$ millions)")
ax.grid(axis="x", visible=False)
plt.tight_layout()
plt.savefig("charts/q3_monthly_spend.png", dpi=150, bbox_inches="tight")
plt.show()
plt.close()
# What drives the spikes? Compare Jan and Dec with the average Feb–Nov month.
by_cat_month = dated.pivot_table(index="month", columns="expense_category",
                                 values="amount", aggfunc="sum")
typical = by_cat_month.loc[2:11].mean()
print("Jan/Dec spend above a typical Feb–Nov month, by category:")
print((by_cat_month.loc[[1, 12]] - typical).T.round(0).map(money))
# Finding: January is 71% above the monthly average ($2.83M vs $1.65M) and December
# is 46% above; Software drives most of both (+$965K in Jan, +$425K in Dec vs a
# typical month), with Marketing adding +$225K in December.

# ── 8. BUSINESS QUESTION 4 ────────────────────────────────────
# Q4: How much money did invoices entered twice put at risk, and where do
#     credit memos cluster?
dup_total = dupes["amount"].sum()
print(f"\nQ4 — {len(dupes)} invoices were entered twice, worth {money(dup_total)} "
      f"({dup_total / gross:.1%} of gross invoiced).")
print(dupes.groupby("vendor")["amount"].agg(["size", "sum"])
           .sort_values("sum", ascending=False).head(5))

cat_mix = pd.DataFrame({
    "share_of_invoices": df.loc[~df["is_credit"], "expense_category"].value_counts(normalize=True),
    "share_of_credits": df.loc[df["is_credit"], "expense_category"].value_counts(normalize=True),
    "credit_count": df.loc[df["is_credit"], "expense_category"].value_counts(),
    "credit_dollars": df.loc[df["is_credit"]].groupby("expense_category")["amount"].sum(),
}).fillna(0).sort_values("share_of_credits", ascending=False)
print(f"\nQ4 — {df['is_credit'].sum()} credit memos worth {money(credits)}:")
print(cat_mix.round(3))

# Chart 4: share of credit memos vs share of all invoices, by category
fig, ax = plt.subplots(figsize=(10, 5))
order = cat_mix.index
x = np.arange(len(order))
w = 0.38
ax.bar(x - w / 2, cat_mix["share_of_invoices"], w, color=MUTED, label="Share of all invoices")
ax.bar(x + w / 2, cat_mix["share_of_credits"], w, color=ACCENT, label="Share of credit memos")
for i, v in enumerate(cat_mix["share_of_credits"]):
    ax.text(i + w / 2, v + 0.008, f"{v:.0%}", ha="center", fontsize=9, color="#333333")
ax.set_xticks(x)
ax.set_xticklabels(order, rotation=0, fontsize=9)
ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))
ax.legend(frameon=False)
plt.title("Travel and Equipment Produce a Disproportionate Share of Credit Memos",
          fontsize=13, fontweight="bold")
plt.xlabel("Expense category")
plt.ylabel("Share of rows in that group (%)")
ax.grid(axis="x", visible=False)
plt.tight_layout()
plt.savefig("charts/q4_credit_memos_by_category.png", dpi=150, bbox_inches="tight")
plt.show()
plt.close()
# Finding: Travel is 18% of invoices but 37% of credit memos, and Equipment is 12% of
# invoices but 28% of credits ($102.5K of the $194.5K credited). Separately, 40
# invoices entered twice would have overpaid vendors $135,057 if paid both times.

# ── 9. SAVE CLEAN DATA ────────────────────────────────────────
df.to_csv("data/clean_data.csv", index=False)
print("\nCapstone complete. Clean data saved to data/clean_data.csv")
