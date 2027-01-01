-- 04_cuttack_debt_check.sql
SELECT year, pillar_debt_capacity,
  d_rating, debt_to_own_source_revenue_value,
  e_rating, iscr_value,
  f_rating, operating_surplus_to_debt_pct_value
FROM `civic-data-sandbox.odisha_fiscal.index_scores`
WHERE city = 'Cuttack'
ORDER BY year;
