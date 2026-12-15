# Who Uses Chicago's Libraries as a Living Room?

Chicago Public Library publishes every branch's visitors, checkouts and computer sessions, month by month. This project combines 15 years of those counts (2011 to October 2026) with the neighborhoods around each branch to ask two questions: is a branch mostly a place to borrow books or a place to use the computers, and which branches came back after COVID?

Write-up: https://bergstromgis.com/work/library-branches.html

| Finding | Poorest quarter of neighborhoods | Richest quarter |
|---|---|---|
| Computer sessions per item checked out, 2025 | 2.2 | 0.15 |
| Items checked out per resident, 2025 | 0.2 | 1.8 |
| Checkouts, 2025 as a share of 2019 | 42% | 77% |
| Computer sessions, 2025 as a share of 2019 | 67% | 88% |
| Households without internet at home | 12% | 5% |

Middle library in each group of 15 or 16 neighborhood libraries, grouped by median household income nearby. Citywide, from 2011 to 2019, visits fell 28%, checkouts 38% and computer sessions 46%.

## Data

- **Visitors, circulation and computer sessions by branch:** City of Chicago Data Portal, one dataset per year per measure (ids in the notebook's settings). Circulation includes renewals made at a branch; ebooks, talking books and online and automatic renewals are separate citywide rows, which the notebook drops.
- **Branch locations:** City of Chicago Data Portal, "Libraries - Locations, Contact Information, and Usual Hours of Operation."
- **City outline:** City of Chicago Data Portal, community areas.
- **Population, kids, median household income, households without internet:** American Community Survey 2020-2024 5-year estimates, by census tract, via the Census API (needs a free key in `~/.census_api_key`).

The downloads aren't in this repo; the notebook fetches them.

## How it works

1. `notebooks/01-library-branches.ipynb` loads every year, matches branch names that change between years, drops rows that aren't branches, flags branches closed for part of a year and branches whose visitor counts jumped in 2025, assigns each city census tract to its nearest branch, and builds a scorecard for every branch. The first run takes a minute or two.
2. `make_figures.py` draws the dark figures for the write-up from the saved results.

`.tools/` holds the script that generates the notebook, and `site/` holds the scripts that build the page on bergstromgis.com.

## Caveats

**Visitor counts after 2024 aren't reliable.** At 21 libraries, visits from March to October 2025 were at least 50% higher than a year earlier, often jumping in a single month, while checkouts there barely moved. That looks like door counters being replaced or moved, so the analysis uses visits only through 2024 and relies on checkouts and computer sessions, which the library's systems log directly.

Service areas are rough: each tract goes to its nearest branch in a straight line, and the central and regional libraries draw from the whole city, so they're left out of the comparisons. Branch checkouts miss ebooks and, since 2020, automatic renewals. ACS figures for small areas have margins of error.

Analysis by Brian Bergstrom.
