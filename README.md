# Odisha Municipal Fiscal Health Index

**Live page:** https://ipsitmohanty.github.io/odisha-municipal-fiscal-health-index/

A small pilot to see how healthy the finances of Odisha's city governments look when you line them up side by side, using only the figures the cities themselves have published.

## Why I did this

Odisha has around 115 urban local bodies, and each one files its accounts on the CityFinance.in portal. The portal already does a lot. A city page has a table of revenue, expenditure, debt, own-source share of revenue and of expenditure, and operating revenue surplus, with an option to compare with other cities. There are also tabs for the balance sheet and income statement (several years side by side, downloadable as a spreadsheet), borrowing and credit rating (empty for the two cities I checked), and service benchmarks, plus a national dashboard, an own-revenue dashboard and a market readiness assessment.

So this project is not a replacement for any of that. The own-source and operating-surplus figures here are the portal's own numbers, and I checked mine against them. What I wanted to add is a single view that keeps a city's story together over a longer run of years (the ratio table on the portal shows three years at a time), a few extra ratios that set debt and staff cost against a city's own income, plain Strong, Watch and Weak ratings with the cut-offs shown, and a small calculator for how much extra own revenue a city would need to reach a chosen share of its income.

I started small with the five municipal corporations: Bhubaneswar, Cuttack, Berhampur, Sambalpur and Rourkela, from FY2016 to FY2024. If it works for five, the same approach could be run for all of them, which is the idea for a longer note on scaling it up.

## What I did

1. Downloaded the accounts for the five cities from CityFinance.in and checked what each city-year actually contained, since not every year is available for every city.
2. Pulled out the key lines (revenue, own taxes and fees, grants, staff cost, interest, debt, cash) and checked my figures against the portal's own dashboard numbers. All 60 comparisons I made matched.
3. Worked out a handful of ratios and grouped them into four areas: how much a city raises itself, whether it covers its running costs, how heavy its debt is, and how much staff cost weighs on its own income.
4. Rated each area Strong, Watch or Weak, then gave each city-year an overall rating.
5. Built a one-page scorecard, a trends chart, and a simple "what would it take" calculator that shows how much extra own revenue a city would need to reach a chosen share of its income.

## What stood out

- **Rourkela, FY2021-22:** on paper the city shows a deficit of about Rs 50 crore. Most of that, Rs 42.7 crore, is depreciation. On the portal's operating basis the gap is about Rs 7 crore.
- **Staff cost:** in FY2021-22 Bhubaneswar's establishment spending was about 0.43 times its own revenue, Rourkela's 1.45 times and Sambalpur's 2.5 times. Berhampur's was 2.4 times in FY2019-20, the last year we have for it.
- **Own revenue:** Bhubaneswar raises about 45% of its income itself. The three smaller cities are between roughly 22% and 32%. Cuttack reaches 66% in FY2023-24, which comes mostly from one Octroi and Toll line, so I have footnoted it rather than read much into it.

## Ground rules I set

- Figures are used exactly as the portal publishes them. I am not auditing or second-guessing the portal.
- The upcoming Finance Commission cycle is background only. The data is too old to say anything about who is ready for what.
- No machine learning. There are 33 usable city-years, which is far too few. Where a city has no data for a year, the page says "no data" and nothing is filled in.

## Things to keep in mind

- It is a small sample. Bhubaneswar has nine years of data, Cuttack and Rourkela eight, Berhampur five and Sambalpur three.
- Only the "how much a city raises itself" cut-offs come from published studies (NIPFP and Janaagraha). The other cut-offs are my own judgement, and the page says so. Treat the ratings as a way of organising the numbers, not as a verdict on any city.
- Because the overall rating needs two strong areas, a city can come out "Strong" overall while one area is only "Watch". That is why the page shows the four areas next to the overall rating.
- This pilot works from the income and expenditure figures and the debt line. It does not use the full balance sheet and income statement detail the portal also publishes. That could be a later addition.
- Missing so far: population (the portal's city pages show Census 2011 figures, but I have not added them), property tax demand and collection, and audit status for most years.

## What is in here

```
docs/        the live page (index.html)
index/       indicators, ratings, cut-offs, sensitivity check, scorecard data, calculator
profiles/    charts and short notes for each city
src/         rate_index.py, which rebuilds the ratings from the indicator file
data_clean/  indicator definitions and the audit-status list
```

## Running it yourself

You need Python and pandas (`pip install -r requirements.txt`).

```
python src/rate_index.py --check     # rebuilds the ratings and confirms they match the saved ones
python index/simulator.py            # prints the "extra revenue needed" examples
```

The raw portal spreadsheets are not in this repo. To redo the earliest steps, download the files from CityFinance.in yourself. Two inputs come from that earlier stage and are read as saved: the footnote flags and the audit status.

## Source

All figures come from the CityFinance.in portal (the downloaded statements, checked against the portal's own dashboard numbers). This repo only holds ratios and indicators worked out from them.

Built by Ipsit Mohanty, Bhubaneswar.


