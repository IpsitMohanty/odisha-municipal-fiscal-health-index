# BigQuery sandbox queries

The CSV at `index/index_scores.csv` was loaded manually into a BigQuery
sandbox dataset named `odisha_fiscal`. The sandbox tables expire after
60 days.

- `01_rating_changes.sql` — Shows years when a city's overall rating changes.
- `02_weak_pillars.sql` — Counts weak pillar ratings for each city.
- `03_latest_standing.sql` — Shows each city's latest rating and own-source share.
- `04_cuttack_debt_check.sql` — Lists Cuttack's debt indicators and ratings by year.

`LAG` compares a year with the previous available year for that city.
The latest available year differs by city. A zero weak count can reflect
missing data, not an absence of weak ratings.
