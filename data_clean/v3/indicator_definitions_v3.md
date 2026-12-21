# Indicator definitions v3

All monetary values are in Rs crore unless the field name explicitly says `rupees`. Workbooks store amounts in rupees; convert by dividing by 10,000,000. The 33 city-years and one source workbook per city-year are taken from `inspection/usable_years.csv` (`selected_file`). No workbook or pre-existing output was changed.

## Missing values and additive sums

Blank, `N/A`, and non-numeric workbook cells remain missing in row-level outputs and for ratios that depend on a single row. Within additive sums only, such missing components contribute zero, as requested. This applies to department totals, own-source revenue, transfer residuals, core expenditure, operating-surplus bridges, Tax-department totals, and liquid resources. `liquid_resources_crore` is calculated only when `Cash and Bank Balance` is numeric; the two investment components contribute zero when missing.

## Revenue and transfers

- `total_revenue_crore`: sum of all numeric rows in the Revenue department, with N/A components treated as zero.
- `own_source_revenue_crore`: sum of Revenue rows `Tax Revenue`, `Fee & User Charges`, `Rental Income from Municipal Properties`, `Sale & Hire charges`, `Income from Investment`, `Interest earned`, and `Other Income`; N/A components count as zero.
- `revenue_others_crore`: Revenue-department row `Others`; N/A counts as zero in the residual formula.
- `transfers_combined`: `total_revenue_crore - own_source_revenue_crore - revenue_others_crore`. This is the residual, not the sum of the grant rows.
- `own_source_share_of_revenue_pct`: `own_source_revenue_crore / total_revenue_crore * 100`.
- `transfers_share_of_revenue_pct`: `transfers_combined / total_revenue_crore * 100`.
- `transfer_reconciliation.csv`: compares the residual to `Revenue Grants, Contributions & Subsidies` + `Assigned Revenues & Compensation` only when both rows are numeric; records the residual-minus-components difference.

## Expenditure and operating surplus

- Portal-basis `total_expenditure_crore` and `portal_basis_operating_surplus_crore` retain the workbook-based expense total, including prior-period items and transfers to reserve funds. Department sums use N/A as zero. Portal basis operating surplus is `total_revenue - total_expenditure + Depreciation on Fixed Assets + Interest & Finance Charges`; N/A depreciation or interest contributes zero to this additive formula.
- `core_expenditure_crore`: sum of Expense-department rows excluding `Prior Period items` and `Transfer to Reserve Funds`; other expense rows remain included. N/A components count as zero.
- `core_operating_surplus_crore`: `total_revenue - core_expenditure + Depreciation on Fixed Assets + Interest & Finance Charges`, with N/A additive components counted as zero.
- `core_operating_surplus_margin_pct`: `core_operating_surplus_crore / total_revenue_crore * 100`.
- `core_vs_portal_operating_surplus_difference_crore`: core operating surplus minus portal-basis operating surplus. A flag is set when the absolute difference is greater than 5% of total revenue.
- `reserve_transfer_items.csv` lists every nonzero `Transfer to Reserve Funds` and `Provisions and Write Off` row. `Provisions and Write Off` stays included in core expenditure.

## Balance-sheet / liquidity and Tax rows

- `liquid_resources_crore`: `Cash and Bank Balance` + `Investment - General Fund` + `Investment - Other Funds`; requires numeric Cash and Bank Balance, while missing investments count as zero.
- `liquid_resources_to_revenue_ratio`: liquid resources / total revenue; blank if the required cash row is missing or revenue is zero. Single-row ratios retained from v2, including `cash_bank_to_revenue_ratio`, keep the ratio blank when their source row is missing.
- Tax-department rows are preserved individually in `tax_department_rows_long.csv` and as city-year columns in `tax_rows_by_city_year_matrix.csv`. `tax_rows_city_year.csv` compares the additive Tax-department sum (N/A as zero) with the Revenue-department `Tax Revenue` row.

## Output files

- `indicators_v3.csv`: revised indicators plus v2 indicator columns retained for context.
- `transfer_reconciliation.csv`: residual-vs-components audit.
- `reserve_transfer_items.csv`: nonzero reserve-transfer and provision/write-off rows.
- `core_surplus_flags.csv`: city-years exceeding the 5%-of-revenue difference threshold.
- `cuttack_revenue_transfers.csv`, `cuttack_tax_department_rows.csv`: requested Cuttack detail.
- `tax_department_rows_long.csv`, `tax_rows_by_city_year_matrix.csv`, `tax_rows_city_year.csv`: Tax rows and reconciliation data.
