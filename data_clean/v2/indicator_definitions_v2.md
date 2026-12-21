# Indicator definitions v2

All money is reported in Rs crore unless a column explicitly says `rupees`. Workbooks contain rupees; conversion is `rupees / 10,000,000`. The selected source is the `selected_file` in `inspection/usable_years.csv`, one source workbook per city-year. N/A, blank, and non-numeric cells are missing, never replaced with zero. When an indicator requires a missing component, that derived indicator is blank. Existing portal-basis columns from `data_clean/indicators.csv` are retained in `indicators_v2.csv`.

## Existing portal-basis indicators (prior-period items included)
- `total_revenue_*`: sum of numeric rows in Revenue department.
- `total_expenditure_*`: sum of numeric rows in Expense department, including `Prior Period items` when numeric.
- `surplus_deficit_*`: total revenue - total expenditure.
- `own_source_revenue_*`: sum of Revenue rows `Tax Revenue`; `Fee & User Charges`; `Rental Income from Municipal Properties`; `Sale & Hire charges`; `Income from Investment`; `Interest earned`; `Other Income`. Generic Revenue `Others` is excluded from own-source.
- `assigned_revenue_crore`: Revenue row `Assigned Revenues & Compensation`.
- `revenue_grants_only_crore`: Revenue row `Revenue Grants, Contributions & Subsidies`.
- Existing `grants_combined_*`: assigned revenue + revenue grants when numeric values are available.
- `own_source_share_of_revenue_pct`: own-source revenue / total revenue * 100.
- Existing combined grants share: combined grants / total revenue * 100. `revenue_grants_only_share_of_revenue_pct` uses revenue grants alone; the supplied portal ?grants share? percentages match this definition, with assigned revenue separately reported.
- `own_source_pct_of_expenditure`: own-source revenue / portal-basis total expenditure * 100.
- `establishment_expenditure_crore` and share: Expense row `Establishment Expenses`; amount / portal-basis total expenditure * 100.
- `operation_maintenance` and share: Expense row `Operation & Maintenance`; amount / portal-basis total expenditure * 100.
- `depreciation_crore` and share: Expense row `Depreciation on Fixed Assets`; amount / portal-basis total expenditure * 100.
- `miscellaneous_expenditure_crore` and share: Expense row `Miscellaneous Expenses`; amount / portal-basis total expenditure * 100.
- `everything_else_expenditure_crore`: portal-basis expenditure minus establishment, operation & maintenance, depreciation and miscellaneous expenses, only when all four components are numeric; its share is this residual / expenditure * 100.
- `cash_and_bank_crore`: Asset row `Cash and Bank Balance`; cash/revenue is cash balance / total revenue (ratio).
- `total_assets_crore`: sum of Asset-department numeric rows.
- `total_debt_crore`: sum of Debt-department numeric rows; `debt_to_assets_ratio` = debt / assets.
- Revenue/expenditure YoY growth: (current total / immediately preceding fiscal-year total - 1) * 100; blank when the adjacent year or denominator is missing/zero.
- `operating_revenue_surplus_crore` (portal basis): (revenue - expenditure) + `Depreciation on Fixed Assets` + `Interest & Finance Charges`.

## Prior-period-item adjusted indicators
- `prior_period_items_crore`: Expense row `Prior Period items`, kept separately. The row is reported in `prior_period_items.csv` only when numeric and non-zero.
- `total_revenue_adj_crore`: total revenue unchanged; the prior-period item is an Expense row.
- `expenditure_adj_crore`: portal-basis expenditure - prior-period items. Blank if either is missing.
- `surplus_before_prior_period_items_crore`: total revenue - adjusted expenditure.
- `operating_surplus_adj_crore`: adjusted surplus + `Depreciation on Fixed Assets` + `Interest & Finance Charges`.
- `own_source_pct_of_expenditure_adj`: own-source revenue / adjusted expenditure * 100.
- Portal-basis expenditure, surplus/deficit, operating surplus and own-source/expenditure columns remain intact for validation.

## Transfers and requested new indicators
- `transfers_combined`: `Revenue Grants, Contributions & Subsidies` + `Assigned Revenues & Compensation`; both rows must be numeric, otherwise missing.
- `transfers_share_of_revenue_pct`: transfers combined / total revenue * 100.
- `operating_surplus_margin_pct`: portal-basis operating revenue surplus / total revenue * 100.
- `debt_to_own_source_revenue`: total debt / own-source revenue (ratio).
- `iscr`: portal-basis operating revenue surplus / Expense row `Interest & Finance Charges`; blank when interest is zero or missing.
- `establishment_pct_of_own_source_revenue`: Expense row `Establishment Expenses` / own-source revenue * 100.
- Liquid resources require all three amounts to be numeric: Asset rows `Cash and Bank Balance` + `Investment - General Fund` + `Investment - Other Funds`. `liquid_resources_to_revenue_ratio` = liquid resources / total revenue. If any component is N/A, both liquid-resource indicators are blank.

## Population-based indicators
- `population_input.csv` intentionally leaves `population_2011` blank for all cities.
- Per capita measures are Rs/person: total revenue rupees / population; own-source revenue rupees / population; adjusted expenditure crore * 10,000,000 / population.
- CSV formula columns evaluate blank until the same-row `population_2011` is filled in a spreadsheet. `indicators_v2_population_formulas.xlsx` additionally has a Population Input sheet and formulas that look up population by city.

## Comparability flags
- Depreciation flag: portal-basis depreciation share of expenditure <8% or >40%.
- Miscellaneous flag: portal-basis miscellaneous-expense share >10%.
- Prior-period flag: absolute prior-period amount / total revenue >5% (absolute size is used so large negative adjustments are also flagged).
- Revenue-grant and assigned-revenue switch flags: an adjacent-year transition between zero/N/A and a positive amount exceeding 10% of that year's total revenue. The switch is a review flag, not proof of reclassification.

## Tax and reconciliation notes
- Tax department rows are listed in `tax_rows_bhubaneswar.csv` for Bhubaneswar FY2021-22 to FY2023-24. `Property Tax` is a revenue category, but no Tax row is explicitly labelled demand, collection, or arrears; collection efficiency is therefore not computed.
- No separate detailed Bhubaneswar income-statement workbook was found; detailed reconciliation was skipped.
