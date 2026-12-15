"""Dark figures for the bergstromgis.com page, built from notebook 01's saved results.

Run after notebook 01:   ~/miniconda3/envs/geo/bin/python make_figures.py
Writes figures/computers_map_dark.png, comeback_dark.png, trend_dark.png and hero_dark.png (1200x630 card).
An optional argument sends the output to another folder.
"""
import sys
import urllib.request
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.lines
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RES, RAW = ROOT / "results", ROOT / "data" / "raw"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "figures"
OUT.mkdir(parents=True, exist_ok=True)
UTM = 26916
CREDIT = "Brian Bergstrom  ·  December 2026  ·  bergstromgis.com"
SOURCE = "Data: Chicago Public Library, via the City of Chicago Data Portal"

# bergstromgis.com brand tokens
BG, TEXT, SUB, MUTED, LAND = "#120D0B", "#F1E7D6", "#D8CAB4", "#B4A28C", "#2A201B"
ORANGE, BLUE = "#e76624", "#338ced"     # validated categorical pair on BG: orange = computers, blue = books
HALO = [pe.withStroke(linewidth=3, foreground=BG)]
plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": TEXT, "axes.edgecolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.labelcolor": MUTED})


def footer(fig, source, y=0.015, what="Map"):
    fig.text(0.04, y, source + f"\n{what} by " + CREDIT, fontsize=9.5, color=MUTED, va="bottom", linespacing=1.5)


def clean_axes(ax):
    ax.set_facecolor(BG)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(LAND)


# ---- shared data -------------------------------------------------------------------------------
ca_file = RAW / "community_areas.geojson"
if not ca_file.exists():
    ca_file.write_bytes(urllib.request.urlopen(
        "https://data.cityofchicago.org/resource/igwz-8jzy.geojson?$limit=100", timeout=120).read())
areas = gpd.read_file(ca_file).to_crs(UTM)
city = areas.dissolve()

card = pd.read_csv(RES / "branch_scorecard.csv").fillna({"notes": ""})
br = gpd.read_file(RES / "branches.gpkg").to_crs(UTM)[["branch", "geometry"]].merge(card, on="branch")
br = br[(br.checkouts_2025 > 0) & (br.computers_2025 > 0)].copy()
br["ratio"] = br.computers_2025 / br.checkouts_2025
br["use"] = br.checkouts_2025 + br.computers_2025
br["s"] = 10 + np.sqrt(br.use) * 0.55
br["c"] = np.where(br.ratio > 1, ORANGE, BLUE)

nb = card[card.notes.isin(["", "counter suspect"]) & card.checkouts_comeback.notna()].copy()
nb["group"] = pd.qcut(nb.median_income, 4, labels=["Poorest quarter", "Second quarter", "Third quarter",
                                                    "Richest quarter"])
groups = nb.groupby("group", observed=True)


def city_map(ax, scale=1.0, labels=True):
    ax.set_facecolor(BG)
    areas.plot(ax=ax, color=LAND, edgecolor=BG, linewidth=0.5)
    order = br.sort_values("use", ascending=False)
    ax.scatter(order.geometry.x, order.geometry.y, s=order.s * scale, color=order.c, edgecolors=BG,
               linewidths=0.7, zorder=4)
    ax.set_axis_off()
    ax.set_aspect("equal")
    if labels:   # label offsets in points, with a thin leader line where the label sits away from its dot
        for name, (ox, oy, ha) in {"Altgeld": (-34, -6, "right"), "Greater Grand Crossing": (72, -40, "left"),
                                   "West Pullman": (-18, 0, "right"),
                                   "Lincoln Park": (14, 0, "left"), "Edgebrook": (-14, 8, "right"),
                                   "Harold Washington Library Center": (16, 0, "left")}.items():
            r = br[br.branch.eq(name)]
            if len(r):
                p = r.geometry.iloc[0]
                lab = {"Harold Washington Library Center": "Harold Washington\n(central library)",
                       "Greater Grand Crossing": "Greater Grand\nCrossing"}.get(name, name)
                far = abs(ox) > 25
                ax.annotate(lab, (p.x, p.y), xytext=(ox, oy), textcoords="offset points", fontsize=9.5,
                            color=TEXT, ha=ha, va="center", path_effects=HALO, zorder=6, linespacing=1.1,
                            arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8, shrinkA=2, shrinkB=6) if far else None)


# ---- 1 · Map: computers or books -----------------------------------------------------------------
fig = plt.figure(figsize=(9, 9.8), facecolor=BG)
ax = fig.add_axes([0.02, 0.1, 0.62, 0.74])
city_map(ax)
ax.set_anchor("N")
fig.text(0.04, 0.975, "At some libraries, people come for the books.\nAt others, they come for the computers",
         fontsize=18, fontweight="bold", va="top", linespacing=1.2)
fig.text(0.04, 0.885, "Every Chicago Public Library location open in 2025. Orange: people used the\ncomputers more "
         "often than they checked items out.", fontsize=11.5, color=SUB, va="top", linespacing=1.4)
lx, ly = 0.66, 0.74
fig.text(lx, ly, "Each dot is a library", fontsize=10.5, color=TEXT, fontweight="bold")
for i, (c, lab) in enumerate([(ORANGE, "More computer sessions\nthan items checked out"),
                              (BLUE, "More items checked out\nthan computer sessions")]):
    y = ly - 0.06 - i * 0.065
    fig.lines.append(matplotlib.lines.Line2D([lx + 0.012], [y + 0.012], marker="o", markersize=10, color=c, lw=0,
                                             transform=fig.transFigure))
    fig.text(lx + 0.035, y, lab, fontsize=10, color=TEXT, linespacing=1.3)
fig.text(lx, ly - 0.2, "Dot size: checkouts plus computer\nsessions in 2025", fontsize=10, color=TEXT,
         linespacing=1.3)
for i, v in enumerate([10_000, 100_000, 300_000]):
    y = ly - 0.27 - i * 0.045
    fig.lines.append(matplotlib.lines.Line2D([lx + 0.02], [y + 0.008], marker="o", lw=0, color=MUTED,
                     markersize=np.sqrt(10 + np.sqrt(v) * 0.55), transform=fig.transFigure))
    fig.text(lx + 0.06, y, f"{v:,}", fontsize=9.5, color=SUB)
fig.text(lx, 0.2, "Checkouts include renewals made\nat the library. Ebooks aren't\ncounted by library.",
         fontsize=9.5, color=MUTED, va="top", linespacing=1.4)
footer(fig, SOURCE + ", 2025. Community areas: City of Chicago.")
fig.savefig(OUT / "computers_map_dark.png", dpi=150, facecolor=BG)
plt.close(fig)
print("wrote", OUT / "computers_map_dark.png")

# ---- 2 · Comeback by neighborhood income ---------------------------------------------------------
med = groups[["checkouts_comeback", "computers_comeback"]].median()
inc = groups.median_income.agg(["min", "max"])
fig = plt.figure(figsize=(9, 5.8), facecolor=BG)
ax = fig.add_axes([0.3, 0.17, 0.62, 0.56])
clean_axes(ax)
y = np.arange(len(med))[::-1] * 1.0
h = 0.34
for yi, (g, r) in zip(y, med.iterrows()):
    for off, col, c in ((h / 2 + 0.02, "checkouts_comeback", BLUE), (-h / 2 - 0.02, "computers_comeback", ORANGE)):
        ax.barh(yi + off, 100 * r[col], height=h, color=c)
        ax.text(100 * r[col] + 1.2, yi + off, f"{100 * r[col]:.0f}%", va="center", fontsize=10, color=TEXT,
                fontweight="bold")
    lo, hi = inc.loc[g]
    ax.text(-3, yi, f"{g}\n\\${lo / 1000:.0f}k to \\${hi / 1000:.0f}k", ha="right", va="center", fontsize=10.5,
            color=TEXT, linespacing=1.35)
ax.plot([100, 100], [-0.6, y.max() + 0.5], color=MUTED, lw=1, ls=(0, (3, 3)))
ax.text(100, y.max() + 0.6, "2019 level", ha="center", va="bottom", fontsize=9.5, color=MUTED)
ax.set_xlim(0, 110)
ax.set_ylim(-0.6, y.max() + 0.85)
ax.set_yticks([])
ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"], fontsize=9.5)
ax.tick_params(axis="x", length=0, pad=4)
fig.legend([matplotlib.lines.Line2D([], [], marker="s", lw=0, markersize=10, color=c) for c in (BLUE, ORANGE)],
           ["Checkouts", "Computer sessions"], loc="upper left", frameon=False, fontsize=10.5, labelcolor=TEXT,
           ncol=2, bbox_to_anchor=(0.035, 0.82), handletextpad=0.4, columnspacing=1.6)
fig.text(0.04, 0.965, "Book borrowing came back in richer neighborhoods.\nIn poorer ones, it's at less than half",
         fontsize=17, fontweight="bold", va="top", linespacing=1.2)
fig.text(0.04, 0.855, "2025 as a share of 2019, middle library in each group. Groups by median household income "
         "nearby.", fontsize=10.5, color=SUB, va="top")
footer(fig, SOURCE + "; U.S. Census Bureau, ACS 2020-2024.\nNeighborhood libraries only (central, regional "
       "and partly closed libraries left out).", what="Chart")
fig.savefig(OUT / "comeback_dark.png", dpi=150, facecolor=BG)
plt.close(fig)
print("wrote", OUT / "comeback_dark.png")

# ---- 3 · The long slide, 2011-2025 -----------------------------------------------------------------
sysm = pd.read_csv(RES / "system_monthly.csv")
yr = sysm[sysm.year <= 2025].groupby(["kind", "year"])["count"].sum().unstack(0) / 1e6
fig = plt.figure(figsize=(9, 5.6), facecolor=BG)
ax = fig.add_axes([0.07, 0.17, 0.72, 0.6])
clean_axes(ax)
ax.grid(axis="y", color=LAND, lw=0.8)
ax.set_axisbelow(True)
lines = [("visits", SUB, "Visits"), ("checkouts", BLUE, "Checkouts"), ("computer_sessions", ORANGE, "Computer\nsessions")]
for kind, c, lab in lines:
    s = yr[kind]
    solid = s.loc[:2024] if kind == "visits" else s
    ax.plot(solid.index, solid.values, color=c, lw=2.2, solid_capstyle="round")
    ax.text(2025.4, s.iloc[-1], f"{lab}\n{s.iloc[-1]:.1f}M", color=TEXT, fontsize=10, va="center", linespacing=1.2)
    ax.text(2011, s.iloc[0] + 0.35, f"{s.iloc[0]:.1f}M", color=TEXT, fontsize=9.5, ha="center", va="bottom")
v = yr["visits"]
ax.plot([2024, 2025], [v[2024], v[2025]], color=SUB, lw=2.2, ls=(0, (2, 2)))
ax.text(2024.2, v[2025] + 0.9, "Door counters\nchanged? (see text)", fontsize=9, color=MUTED, ha="center",
        linespacing=1.2)
ax.axvspan(2019.95, 2021.05, color=LAND, alpha=0.6, lw=0, zorder=0)
ax.text(2020.5, 12.4, "COVID\nclosures", ha="center", va="top", fontsize=9, color=MUTED, linespacing=1.2)
ax.set_xlim(2010.5, 2025.3)
ax.set_ylim(0, 12.5)
ax.set_xticks(range(2011, 2026, 2), [str(y) for y in range(2011, 2026, 2)], fontsize=9.5)
ax.set_yticks([0, 4, 8, 12], ["0", "4M", "8M", "12M"], fontsize=9.5)
ax.tick_params(length=0, pad=4)
fig.text(0.04, 0.965, "Chicago's libraries were losing visitors\nlong before COVID", fontsize=17, fontweight="bold",
         va="top", linespacing=1.2)
fig.text(0.04, 0.855, "All Chicago Public Library locations, per year, 2011-2025", fontsize=10.5, color=SUB, va="top")
footer(fig, SOURCE + ". Checkouts include renewals made at a library; ebooks and\nautomatic renewals are left out.",
       what="Chart")
fig.savefig(OUT / "trend_dark.png", dpi=150, facecolor=BG)
plt.close(fig)
print("wrote", OUT / "trend_dark.png")

# ---- 4 · Hero card, 1200 x 630 ---------------------------------------------------------------------
fig = plt.figure(figsize=(8, 4.2), dpi=150, facecolor=BG)
ax = fig.add_axes([0.55, 0.03, 0.42, 0.94])
city_map(ax, scale=0.45, labels=False)
fig.text(0.05, 0.84, "Who uses Chicago's\nlibraries as a\nliving room?", fontsize=21, fontweight="bold", color=TEXT,
         va="top", linespacing=1.15)
fig.text(0.05, 0.42, "In the poorest neighborhoods, people use\nthe library computers twice for every\nbook they "
         "check out. In the richest,\nit's once for every seven.", fontsize=10, color=SUB, va="top", linespacing=1.5)
fig.text(0.05, 0.04, "bergstromgis.com", fontsize=8, color=MUTED)
fig.savefig(OUT / "hero_dark.png", dpi=150, facecolor=BG)
plt.close(fig)
print("wrote", OUT / "hero_dark.png")
