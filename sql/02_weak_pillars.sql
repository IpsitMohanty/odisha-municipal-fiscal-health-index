-- 02_weak_pillars.sql
SELECT city,
  COUNT(*) AS years_in_table,
  COUNTIF(UPPER(pillar_self_reliance) = 'WEAK') AS weak_self_reliance,
  COUNTIF(UPPER(pillar_operating_position) = 'WEAK') AS weak_operating,
  COUNTIF(UPPER(pillar_debt_capacity) = 'WEAK') AS weak_debt,
  COUNTIF(UPPER(pillar_staff_cost_burden) = 'WEAK') AS weak_staff_cost
FROM `civic-data-sandbox.odisha_fiscal.index_scores`
GROUP BY city
ORDER BY city;
