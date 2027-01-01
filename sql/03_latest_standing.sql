-- 03_latest_standing.sql
SELECT city, year, overall_rating,
  ROUND(own_source_share_of_revenue_pct_value, 1) AS own_source_pct
FROM `civic-data-sandbox.odisha_fiscal.index_scores`
QUALIFY ROW_NUMBER() OVER (PARTITION BY city ORDER BY year DESC) = 1
ORDER BY own_source_pct DESC;
