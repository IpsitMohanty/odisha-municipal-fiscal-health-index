-- 01_rating_changes.sql
SELECT city, previous_year, previous_rating, year, overall_rating
FROM (
  SELECT city, year, overall_rating,
    LAG(year) OVER (PARTITION BY city ORDER BY year) AS previous_year,
    LAG(overall_rating) OVER (PARTITION BY city ORDER BY year) AS previous_rating
  FROM `civic-data-sandbox.odisha_fiscal.index_scores`
)
WHERE overall_rating != previous_rating
ORDER BY city, year;
