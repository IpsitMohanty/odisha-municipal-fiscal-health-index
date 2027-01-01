# Odisha Municipal Fiscal Health Index

**Live page:** https://ipsitmohanty.github.io/odisha-municipal-fiscal-health-index/

A scorecard for five Odisha municipal corporations (Bhubaneswar, Cuttack, Berhampur, Sambalpur and Rourkela), FY2016 to FY2024, built from the published accounts on CityFinance.in.

## Why and what

CityFinance.in already publishes each city's accounts and a set of ratios. This project brings several of them into one view per city and adds a few more, so that debt and staff cost can be read against what a city raises itself. It asks four questions: how much a city raises itself, whether it covers its running costs, how heavy its debt is, and how much staff cost weighs on its own income. Each city-year is rated Strong, Watch or Weak, with the cut-offs shown on the page.

Figures are used as the portal publishes them, and were checked against the portal's own numbers (60 of 60 comparisons matched). The sample is small, 33 usable city-years, and where a city has no data the page says "no data" and nothing is filled in. Only the own-revenue cut-offs come from published studies (NIPFP and Janaagraha). The rest are set by the author, so the ratings organise the numbers and are not a verdict on any city.

The pilot covers the five municipal corporations only.

## The simulator

Pick a city, a base year, a target share of total revenue that the city raises itself (40% to 70%), and the number of years to get there. The page shows:

- the extra own revenue needed, in Rs crore
- the growth per year that would take
- the city's own yearly growth over the years available, for comparison (shown only when the data spans at least four years)

The extra revenue is worked out as (target × total revenue − own revenue) ÷ (1 − target), with grants and transfers held fixed. It is arithmetic, not a forecast. For example, Rourkela in 2022-23 would need about Rs 68 crore more to reach 52%, which is about 31% growth a year for five years, against about 11% a year in its own history.

## Property-gap demo: which buildings would you check first?

The scorecard shows how much a city raises itself. This demo explores
one practical follow-up: comparing building footprints with tax records
to decide what to check in the field.

It uses a small part of Bhubaneswar and made-up tax records. It says
nothing about any real property or why a city got its rating. On the
synthetic data, 86–89% of holdings were matched to the right building.

[Open the interactive map](https://ipsitmohanty.github.io/odisha-municipal-fiscal-health-index/property-gap.html)
· [How it works and how to run it](property_gap/README.md)

## What is in here

```
docs/        the live pages (index.html, property-gap.html)
index/       indicators, ratings, cut-offs, sensitivity check, scorecard data, simulator
profiles/    charts and short notes for each city
src/         rate_index.py, which rebuilds the ratings from the indicator file
data_clean/  indicator definitions and the audit-status list
property_gap/ synthetic footprint review and field-verification demonstration
sql/        BigQuery SQL examples for rating changes, weak pillars, latest standing
```

## Running it

You need Python and pandas (`pip install -r requirements.txt`).

```
python src/rate_index.py --check     # rebuilds the ratings and confirms they match the saved ones
python index/simulator.py            # prints the revenue-gap examples
```

The raw portal spreadsheets are not in this repo. Footnote flags and audit status come from that earlier stage and are read as saved.

## Source

All figures come from CityFinance.in. This repo holds only indicators worked out from them.

Built by Ipsit Mohanty, Bhubaneswar.
