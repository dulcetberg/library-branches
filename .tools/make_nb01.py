import json
from pathlib import Path

cells = []
def md(s): cells.append({"cell_type": "markdown", "id": f"c{len(cells):02d}", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "id": f"c{len(cells):02d}", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# 01 · The library as a living room: Chicago Public Library branches, 2011-2026

Chicago has 80-some neighborhood libraries. This notebook asks:

1. **Did people come back after COVID?** Checkouts and computer sessions in 2025 compared with 2019, branch by branch, and visits through 2024.
2. **Is a branch a place to borrow books or a place to be?** Computer sessions and checkouts per visit and per resident, and how that lines up with income and home internet access nearby.

**A warning about visit counts.** Visits come from door counters, and the city notes the count depends on where each counter sits. In 2025, visits at about 20 branches jumped 50% or more (some doubled in a single month) while their checkouts stayed flat. That looks like counters being replaced or moved, not new visitors. So this notebook uses visits only through 2024, flags the branches that jumped, and leans on checkouts and computer sessions, which the library's systems log directly.

**Data:**
- **Chicago Public Library on the city data portal:** one dataset per year for visitors, circulation (checkouts and renewals) and computer sessions, monthly by branch. Visitors and circulation run 2011 through October 2026; computer sessions through 2025.
- **Branch locations** (city data portal, current list).
- **Who lives around each branch:** ACS 2020-2024 5-year estimates by census tract (population, kids, median income, households without internet), each tract assigned to its nearest branch.

**To run:** Run All (the geo environment's Python 3 kernel). The first run downloads about 50 small files from the data portal and takes a minute or two.
""")

code(r"""
import json, os, re, urllib.request
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

pd.set_option("display.width", 170)
pd.set_option("display.max_rows", 120)

ROOT = Path(os.environ.get("LIB_ROOT", Path.home() / "library-branches"))
RAW, RES = ROOT / "data" / "raw", ROOT / "results"
for p in (RAW, RES):
    p.mkdir(parents=True, exist_ok=True)

# ---- settings ----
# One city data portal dataset per year (ids from the portal's catalog, checked 2026-12-15).
VISITORS = {2011: "xxwy-zyzu", 2012: "zh3n-jtnt", 2013: "x74m-smqb", 2014: "si8n-dg3u", 2015: "7imc-umy4",
            2016: "cpc6-pxmp", 2017: "bk6j-nu5x", 2018: "i7zz-iiza", 2019: "sw6v-npyj", 2020: "pb9h-bnh4",
            2021: "8i46-4b7w", 2022: "ykhx-yxn9", 2023: "74j2-zzz4", 2024: "dx99-mui6", 2025: "5bkj-pkcq",
            2026: "gy5m-7w2w"}
CIRCULATION = {2011: "tfmt-mmy2", 2012: "jsdv-pwf2", 2013: "ti44-vee7", 2014: "hr6z-8bf2", 2015: "btuv-tuhu",
               2016: "acer-3nmf", 2017: "ifsu-hcvf", 2018: "nnnz-7br3", 2019: "8rsv-tvu9", 2020: "v5qm-a67f",
               2021: "97es-3tbw", 2022: "er3q-e4ek", 2023: "6v4c-vqh3", 2024: "utjc-493b", 2025: "pa96-hr6s",
               2026: "ds8a-hwvu"}
COMPUTERS = {2011: "6uah-qehh", 2012: "7fu8-t497", 2013: "qrxi-q28n", 2014: "sm42-rtph", 2015: "ihqp-pbuk",
             2016: "w7uw-j3pp", 2017: "8xex-yi9w", 2018: "jf4r-ngpg", 2019: "fhfm-vdz3", 2020: "brju-5v96",
             2021: "hcqe-be23", 2022: "26kv-zc52", 2023: "337m-mza5", 2024: "hd3j-d2mr", 2025: "vnpi-bar2"}
LOCATIONS = "x8fc-8rcq"
CITY = "igwz-8jzy"                  # Boundaries - Community Areas (dissolved into the city)
BASE, NOW = 2019, 2025              # before COVID vs the latest full year
VISITS_YEAR = 2024                  # last year before the 2025 jumps in door-counter visits
JUMP = 1.5                          # visits up this much (Mar-Oct 2025 vs 2024) with flat checkouts = counter suspect
PULLED = "2026-12-15"
UTM = 26916
# ------------------
CENSUS_KEY = (Path.home() / ".census_api_key").read_text().strip()
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december"]

def portal(dsid, name):
    f = RAW / f"{name}.json"
    if not f.exists():
        url = f"https://data.cityofchicago.org/resource/{dsid}.json?$limit=5000"
        f.write_text(urllib.request.urlopen(url, timeout=120).read().decode())
    return json.loads(f.read_text())
""")

md(r"""
## 1 · Load every year into one table

Branch names drift between years (an asterisk on 2011-2014 visitor names, "Sulzer Regional" vs "Sulzer Regional Library", a misspelled "Harold Washtington", the two Daley branches written three ways). The circulation files also have rows that aren't branches at all: online and phone renewals, ebooks, talking books. Those are set aside and listed so you can see what was dropped.
""")

code(r"""
RENAME = {
    "Harold Washtington Library Center": "Harold Washington Library Center",
    "Sulzer Regional Library": "Sulzer Regional", "Woodson Regional Library": "Woodson Regional",
    "Legler": "Legler Regional",
    "Daley, Richard J.": "Daley, Richard J.-Bridgeport", "Daley, Richard M.": "Daley, Richard M.-W Humboldt",
    "Obama Presidential Center Branch Library": "Obama Presidential Center Library",
}
NOT_BRANCHES = re.compile(r"renewal|download|ebook|talking book|^total$|^$", re.I)

def clean_name(n):
    n = " ".join(str(n or "").split()).rstrip("*").strip()
    n = re.sub(r"\s*-\s*", "-", n).replace("W. Humboldt", "W Humboldt")   # "Daley, Richard J. -Bridgeport" etc.
    if n.isupper():
        n = n.title()
    return RENAME.get(n, n)

rows, dropped = [], []
for kind, ids in (("visits", VISITORS), ("checkouts", CIRCULATION), ("computer_sessions", COMPUTERS)):
    for year, dsid in ids.items():
        for r in portal(dsid, f"{kind}_{year}"):
            loc_name = r.get("location") if isinstance(r.get("location"), str) else None   # 2020+ "location" is a map point
            name = clean_name(r.get("branch") or loc_name)
            vals = {m: pd.to_numeric(str(r.get(m, "")).replace(",", ""), errors="coerce") for m in MONTHS}
            if NOT_BRANCHES.search(name):
                dropped.append((kind, year, name, float(np.nansum(list(vals.values())))))
                continue
            for i, m in enumerate(MONTHS, 1):
                if not np.isnan(vals[m]):
                    rows.append((name, kind, year, i, vals[m]))

monthly = pd.DataFrame(rows, columns=["branch", "kind", "year", "month", "count"])
dropped = pd.DataFrame(dropped, columns=["kind", "year", "row", "total"])
print(f"{len(monthly):,} branch-month counts, {monthly.branch.nunique()} branch names")
print("\nRows set aside (not branches):")
print(dropped.groupby(["kind", "row"]).agg(years=("year", "count"), total=("total", "sum")).round(0).to_string())
""")

md(r"""
### Check: system totals by year

A big jump or drop in one year usually means a data problem (a duplicate row, a new counting method), not a real change. Look before trusting the trend. The last column shows how many months each year has.
""")

code(r"""
yearly = (monthly.groupby(["kind", "year"])
          .agg(total=("count", "sum"), branches=("branch", "nunique"), months=("month", "nunique"))
          .reset_index())
print(yearly.pivot(index="year", columns="kind", values="total").round(0).astype("Int64").to_string())
print()
print(yearly.pivot(index="year", columns="kind", values="months").to_string())

# For any year where checkouts jump more than 40% from the year before, show the branches that drove it.
ck = monthly[monthly.kind == "checkouts"].groupby(["year", "branch"])["count"].sum().unstack(0)
for y in ck.columns[1:]:
    jump = ck[y].sum() / ck[y - 1].sum() - 1
    if abs(jump) > 0.4 and y in ck and (y - 1) in ck:
        print(f"\nCheckouts {y - 1} -> {y}: {jump:+.0%}. Biggest branch changes:")
        print((ck[y] - ck[y - 1]).sort_values(ascending=False).head(8).round(0).to_string())
""")

md(r"""
### Check: sudden jumps in visit counts

For each branch, visits and checkouts for March-October 2025 compared with the same months of 2024. A branch whose visits jumped by half or more while its checkouts barely moved is flagged as a **counter suspect**. The last table shows the citywide visit trend with and without them.
""")

code(r"""
def window(kind, year, months=range(3, 11)):
    x = monthly[(monthly.kind == kind) & (monthly.year == year) & monthly.month.isin(months)]
    return x.groupby("branch")["count"].sum()

jumps = pd.DataFrame({
    "visits_2024": window("visits", 2024), "visits_2025": window("visits", 2025),
    "checkouts_ratio": window("checkouts", 2025) / window("checkouts", 2024),
})
jumps["visits_ratio"] = jumps.visits_2025 / jumps.visits_2024
jumps = jumps[jumps.visits_2024 > 5000]            # skip branches that were mostly closed in 2024
COUNTER_SUSPECT = jumps[(jumps.visits_ratio > JUMP) & (jumps.checkouts_ratio < 1.25)].index.tolist()
print(f"{len(COUNTER_SUSPECT)} branches with visits up {JUMP}x or more and flat checkouts:\n")
print(jumps.loc[COUNTER_SUSPECT, ["visits_ratio", "checkouts_ratio"]].sort_values("visits_ratio", ascending=False)
      .round(2).to_string())
print(f"\nMedian visits ratio, all other branches: {jumps.drop(COUNTER_SUSPECT).visits_ratio.median():.2f}")

vis = monthly[monthly.kind == "visits"]
both = pd.DataFrame({"all branches": vis.groupby("year")["count"].sum(),
                     "without counter suspects": vis[~vis.branch.isin(COUNTER_SUSPECT)].groupby("year")["count"].sum()})
print(f"\nVisits as a share of {BASE} (2026 is January-October only):")
print((both / both.loc[BASE]).loc[BASE:].round(2).to_string())
""")

md(r"""
## 2 · The system over time

Monthly visits, checkouts and computer sessions across all branches, 2011 to October 2026. Visits after 2024 are shaded because of the counter jumps above.
""")

code(r"""
sysm = (monthly.groupby(["kind", "year", "month"])["count"].sum().reset_index())
sysm["date"] = pd.to_datetime(dict(year=sysm.year, month=sysm.month, day=1))
fig, ax = plt.subplots(figsize=(11, 4))
for kind in ["visits", "checkouts", "computer_sessions"]:
    s = sysm[sysm.kind == kind].set_index("date")["count"] / 1e3
    ax.plot(s.index, s.values, label=kind.replace("_", " "))
ax.axvspan(pd.Timestamp("2025-01-01"), sysm.date.max(), color="0.85", zorder=0, label="visits unreliable")
ax.set_ylabel("thousands per month"); ax.legend(); ax.grid(alpha=0.3)
ax.set_title("Chicago Public Library, all branches")
plt.show()

# Same-months comparison so 2026 (Jan-Oct only) is fair.
last_month = int(sysm[(sysm.kind == "visits") & (sysm.year == 2026)].month.max())
jan_to = sysm[sysm.month <= last_month].groupby(["kind", "year"])["count"].sum().unstack(0)
print(f"January-{MONTHS[last_month - 1].title()} totals, as a share of {BASE}:")
print((jan_to / jan_to.loc[BASE]).round(2).to_string())
""")

md(r"""
## 3 · Branches: where they are and who lives around them

Each census tract in the city is assigned to its nearest branch (straight-line distance from the tract's center). That's a rough service area: people don't always use the closest library, and the Harold Washington Library Center and the three regional libraries (Sulzer, Woodson, Legler) draw from much farther away. Treat per-resident numbers for those four with caution.
""")

code(r"""
loc = pd.DataFrame(portal(LOCATIONS, "locations"))
loc["branch"] = loc["branch_"].map(clean_name)
loc["lat"] = loc.location.map(lambda d: float(d["latitude"]))
loc["lon"] = loc.location.map(lambda d: float(d["longitude"]))
branches = gpd.GeoDataFrame(loc[["branch", "address", "service_hours"]],
                            geometry=gpd.points_from_xy(loc.lon, loc.lat), crs=4326).to_crs(UTM)

have = set(monthly[monthly.year == NOW].branch)
print("In the location list but no", NOW, "counts:", sorted(set(branches.branch) - have))
print("Counts in", NOW, "but not in the location list:", sorted(have - set(branches.branch)))
""")

code(r"""
city = gpd.GeoDataFrame.from_features(requests.get(
    f"https://data.cityofchicago.org/resource/{CITY}.geojson?$limit=100", timeout=120).json(), crs=4326).to_crs(UTM)
city = city[["geometry"]].dissolve()

tf = RAW / "cb_2024_17_tract_500k.zip"
if not tf.exists():
    tf.write_bytes(requests.get("https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_17_tract_500k.zip", timeout=300).content)
tracts = gpd.read_file(tf)
tracts = tracts[tracts.COUNTYFP == "031"].to_crs(UTM)

acs_vars = {"B01003_001E": "people", "B09001_001E": "kids", "B19013_001E": "median_income",
            "B28002_001E": "households", "B28002_013E": "no_internet"}
af = RAW / "acs2024_cook_tracts.json"
if not af.exists():
    url = ("https://api.census.gov/data/2024/acs/acs5?get=" + ",".join(acs_vars) +
           "&for=tract:*&in=state:17%20county:031&key=" + CENSUS_KEY)
    af.write_text(requests.get(url, timeout=120).text)
a = json.loads(af.read_text())
acs = pd.DataFrame(a[1:], columns=a[0]).rename(columns=acs_vars)
for c in acs_vars.values():
    acs[c] = pd.to_numeric(acs[c], errors="coerce")
acs.loc[acs.median_income < 0, "median_income"] = np.nan          # Census uses -666666666 for "not available"
acs["GEOID"] = "17031" + acs.tract
tracts = tracts.merge(acs[["GEOID", *acs_vars.values()]], on="GEOID")

# Tracts whose center is inside the city, assigned to the nearest branch.
cent = tracts.copy(); cent["geometry"] = tracts.representative_point()
cent = cent[cent.within(city.union_all())]
cent = gpd.sjoin_nearest(cent, branches[["branch", "geometry"]], distance_col="dist_m")
print(f"{len(cent)} city tracts, {cent.people.sum():,.0f} people, assigned to {cent.branch.nunique()} branches")
print(f"Median distance from a tract to its nearest branch: {cent.dist_m.median():,.0f} m")
""")

md(r"""
## 4 · Branch scorecard

For each branch, and the neighborhood around it:

- **Comeback:** checkouts and computer sessions in 2025, and visits in 2024, each divided by the same measure in 2019. A value of 0.8 means 80% of the 2019 level.
- **Per resident:** visits (2024), checkouts and computer sessions (2025) per person living in the branch's area.
- **Per visit:** checkouts and computer sessions per visit, both from 2024 so the numbers come from the same year.
- **Notes** flag the central and regional libraries, branches closed part of a year (renovations, moves), and counter suspects.
- **Median income** is the median of the tracts around the branch, weighted by households.
""")

code(r"""
def wmedian(v, w):
    o = np.argsort(v.values); v, w = v.values[o], w.values[o]
    ok = ~np.isnan(v); v, w = v[ok], w[ok]
    return v[np.searchsorted(np.cumsum(w), w.sum() / 2)] if len(v) else np.nan

area = cent.groupby("branch").apply(lambda g: pd.Series({
    "people": g.people.sum(), "kids": g.kids.sum(),
    "median_income": wmedian(g.median_income, g.households),
    "no_internet_pct": 100 * g.no_internet.sum() / g.households.sum(),
}), include_groups=False)

tot = monthly.groupby(["branch", "kind", "year"])["count"].sum().unstack(["kind", "year"])
nmonths = (monthly[(monthly.kind == "visits") & (monthly["count"] > 0)]
           .groupby(["branch", "year"]).month.nunique().unstack())       # months the branch actually had visitors
V, N = VISITS_YEAR, NOW
card = pd.DataFrame({f"{k}_{y}": tot[(kind, y)]
                     for k, kind in (("visits", "visits"), ("checkouts", "checkouts"), ("computers", "computer_sessions"))
                     for y in sorted({BASE, V, N})}).join(area)
card["checkouts_comeback"] = card[f"checkouts_{N}"] / card[f"checkouts_{BASE}"]
card["computers_comeback"] = card[f"computers_{N}"] / card[f"computers_{BASE}"]
card["visits_comeback"] = card[f"visits_{V}"] / card[f"visits_{BASE}"]
card["visits_per_resident"] = card[f"visits_{V}"] / card.people
card["checkouts_per_resident"] = card[f"checkouts_{N}"] / card.people
card["computers_per_100_residents"] = 100 * card[f"computers_{N}"] / card.people
card["checkouts_per_visit"] = card[f"checkouts_{V}"] / card[f"visits_{V}"]
card["computers_per_100_visits"] = 100 * card[f"computers_{V}"] / card[f"visits_{V}"]
card["computers_per_checkout"] = card[f"computers_{N}"] / card[f"checkouts_{N}"]
BIG = ["Harold Washington Library Center", "Sulzer Regional", "Woodson Regional", "Legler Regional"]
card["notes"] = ""
card.loc[card.index.isin(BIG), "notes"] = "central/regional"
short = nmonths.reindex(columns=sorted({BASE, V, N})).fillna(0).lt(12).any(axis=1)
card.loc[card.index.isin(short[short].index), "notes"] += " partial year"
card.loc[card[f"visits_{BASE}"].isna(), "notes"] += f" no {BASE} data"
card.loc[card.index.isin(COUNTER_SUSPECT), "notes"] += " counter suspect"
card["notes"] = card.notes.str.strip()

show = ["checkouts_comeback", "computers_comeback", "visits_comeback", "checkouts_per_visit",
        "computers_per_100_visits", "computers_per_checkout", "people", "median_income", "no_internet_pct", "notes"]
print(card[show].sort_values("checkouts_comeback", ascending=False).round(2).to_string())
""")

md(r"""
### Check: partial years and odd values

Before believing a branch's comeback number, make sure it was open all of 2019, 2024 and 2025. Months with zero or missing visits usually mean a closure (renovation, a move), which the comeback number would misread.
""")

code(r"""
v = monthly[monthly.kind == "visits"].pivot_table(index="branch", columns="year", values="count", aggfunc="sum")
zeros = (monthly[(monthly.kind == "visits") & (monthly["count"] == 0)]
         .groupby(["branch", "year"]).month.count().unstack(fill_value=0))
print("Months with zero visits, by branch and year (2017 on):")
print(zeros.loc[:, [c for c in zeros.columns if c >= 2017]].loc[lambda d: d.sum(axis=1) > 0].to_string())
print("\nBranches missing from some years:")
print(v.isna().loc[lambda d: d.any(axis=1)].apply(lambda r: [y for y, m in r.items() if m], axis=1).to_string())
""")

md(r"""
## 5 · Does the neighborhood predict how a branch is used?

Neighborhood branches only: the central library, regionals and partial-year branches are left out. Counter suspects stay in, because every measure here uses visits from 2024 or no visits at all. Spearman rank correlations, so a few extreme branches don't drive the result.
""")

code(r"""
nb = card[(card.notes.isin(["", "counter suspect"])) & card.checkouts_comeback.notna()].copy()
cols = ["checkouts_comeback", "computers_comeback", "visits_comeback", "visits_per_resident",
        "checkouts_per_resident", "computers_per_100_residents", "checkouts_per_visit", "computers_per_100_visits",
        "computers_per_checkout"]
print(f"{len(nb)} neighborhood branches\n")
print(nb[cols + ["median_income", "no_internet_pct"]].corr(method="spearman")
      .loc[cols, ["median_income", "no_internet_pct"]].round(2).to_string())

fig, axes = plt.subplots(1, 3, figsize=(13, 4))
for ax, c in zip(axes, ["checkouts_comeback", "checkouts_per_visit", "computers_per_checkout"]):
    ax.scatter(nb.median_income / 1e3, nb[c], s=18)
    ax.set_xlabel("median household income nearby ($1,000s)"); ax.set_title(c.replace("_", " "))
    ax.grid(alpha=0.3)
plt.tight_layout(); plt.show()

# Income quartiles of branches, side by side.
nb["income_group"] = pd.qcut(nb.median_income, 4, labels=["lowest", "lower-middle", "upper-middle", "highest"])
print(nb.groupby("income_group", observed=True)[cols + ["no_internet_pct"]].median().round(2).to_string())
""")

md(r"""
## 6 · Save results
""")

code(r"""
card.reset_index(names="branch").to_csv(RES / "branch_scorecard.csv", index=False)
monthly.to_parquet(RES / "branch_monthly.parquet", index=False)
sysm.to_csv(RES / "system_monthly.csv", index=False)
branches.to_crs(4326).merge(card.reset_index(names="branch"), on="branch", how="left").to_file(
    RES / "branches.gpkg", driver="GPKG")
cent[["GEOID", "branch", "people", "median_income", "no_internet", "households", "geometry"]].to_file(
    RES / "tract_service_areas.gpkg", driver="GPKG")
print("saved:", *sorted(p.name for p in RES.iterdir()))
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3 (ipykernel)", "language": "python", "name": "python3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
root = Path(__file__).resolve().parents[1]
(root / "notebooks").mkdir(exist_ok=True)
(root / "notebooks" / "01-library-branches.ipynb").write_text(json.dumps(nb, indent=1))
print("wrote notebooks/01-library-branches.ipynb with", len(cells), "cells")
