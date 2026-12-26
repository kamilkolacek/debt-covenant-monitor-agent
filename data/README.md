# Sample data: debt covenant monitor

Everything here is synthetic, for the fictional Lumina Streaming Co. and a made-up credit agreement with a made-up
agent bank. Amounts are USD. The latest test date is September 30, 2026 (Q3 2026); its compliance certificate was
due November 14, 2026. Northbeam Audio was acquired July 1, 2026 and Kestrel Media October 1, 2026 (the same
companies the coa-mapping-agent maps).

| File | What it holds |
|---|---|
| credit_agreement_excerpt.md | Definitions, Section 7.11 covenants, the equity cure and the compliance certificate clause |
| covenant_terms.csv | The covenants as rows: formula parts, comparator, threshold, step-down dates |
| trial_balance_lumina_ytd.csv | Lumina's consolidated trial balance on its standard chart, year to date, at 7 quarter-ends (Mar 2025 to Sep 2026) |
| debt_schedule.csv | Term loan, revolver, letters of credit, finance leases, cash interest and principal paid, by quarter |
| cash_and_capex.csv | Unrestricted and restricted cash, capex (and the part financed by leases), cash taxes, restricted payments |
| ebitda_adjustments_proposed.csv | Ten EBITDA add-backs as management proposed them; some are wrong on purpose |
| forecast_quarterly.csv | Base and downside forecast, Q4 2026 to Q3 2027, as exported from a planning model |
| answer_key_adjustments.csv | The right call on each proposed add-back, with the clause it rests on |
| answer_key_covenants.csv | Every covenant result for Q4 2025 to Q3 2026, plus the FY2026 capex check |
| answer_key_forecast.csv | Forward leverage by scenario, with the June 2027 step-down |

Notes:

- Income statement accounts in the trial balance are year to date, so a quarter is this quarter-end minus the last
  one in the same year, and a Test Period sums four quarters.
- Account 2600 shows loans **net** of unamortized financing fees. Covenant debt uses principal from debt_schedule.csv.
- Account 1000 includes $4,000,000 of restricted cash. Only unrestricted cash nets against debt.
- Account 2500 (operating leases) is not debt under frozen GAAP. Finance leases sit in 2700 and are debt.
- Interest expense (7000) includes $100,000 a quarter of fee amortization, which cash interest excludes.
- In forecast_quarterly.csv, reported_ebitda is net income plus interest, taxes, D&A and stock compensation;
  expected_addbacks fall in the capped clause (h) bucket; pro_forma_acquired_ebitda is the acquired companies'
  EBITDA for the part of that row's Test Period before they were owned.

Fixes and known issues:

- Dec 26, 2026: account 7100 (other income and expense) was written with the wrong sign. It is now a
  credit (income), including the $800,000 gain on sale in Q3 2026. The trial balance and answer keys
  were rebuilt with both `tools/` scripts.
- Still open, and changing no covenant figure: unamortized fees fall $50,000 a quarter while fee
  amortization is $100,000; lease-financed capex doesn't add to the finance lease balance; and account
  2700 is the balancing figure, so finance leases can't be tied to the ledger (use debt_schedule.csv).
