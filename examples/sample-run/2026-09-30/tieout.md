# Tie-out

Test date 2026-09-30. Review queue: 14 open item(s).

| Status | Check |
|---|---|
| PASS | covenant_terms.csv matches the credit agreement (limits, step-downs, caps) |
| PASS | Data ties out: 35 of 35 required checks |
| PASS | Every proposed add-back has an approved call |
| PASS | EBITDA bridge foots to Adjusted EBITDA 59,712,950.00 |
| PASS | Every covenant result in covenant_results.csv appears in the certificate draft |
| PASS | Certificate is marked DRAFT and its signature block is blank |

## Data checks

Required checks: 35 of 35 pass.
Rollforward notes: 19 of 34 pass.

### Required checks

| Check | Period | Ledger / expected | Schedule / actual | Difference | Status |
|---|---|---:|---:|---:|---|
| Trial balance balances (debits minus credits) | 2025-03-31 | 0.00 | 0.00 | 0.00 | PASS |
| Trial balance balances (debits minus credits) | 2025-06-30 | 0.00 | 0.00 | 0.00 | PASS |
| Trial balance balances (debits minus credits) | 2025-09-30 | 0.00 | 0.00 | 0.00 | PASS |
| Trial balance balances (debits minus credits) | 2025-12-31 | 0.00 | 0.00 | 0.00 | PASS |
| Trial balance balances (debits minus credits) | 2026-03-31 | 0.00 | 0.00 | 0.00 | PASS |
| Trial balance balances (debits minus credits) | 2026-06-30 | 0.00 | 0.00 | 0.00 | PASS |
| Trial balance balances (debits minus credits) | 2026-09-30 | 0.00 | 0.00 | 0.00 | PASS |
| Quarters add back to year to date (largest gap, any account) | 2025-03-31 | 0.00 | 0.00 | 0.00 | PASS |
| Quarters add back to year to date (largest gap, any account) | 2025-06-30 | 0.00 | 0.00 | 0.00 | PASS |
| Quarters add back to year to date (largest gap, any account) | 2025-09-30 | 0.00 | -0.00 | -0.00 | PASS |
| Quarters add back to year to date (largest gap, any account) | 2025-12-31 | 0.00 | 0.00 | 0.00 | PASS |
| Quarters add back to year to date (largest gap, any account) | 2026-03-31 | 0.00 | 0.00 | 0.00 | PASS |
| Quarters add back to year to date (largest gap, any account) | 2026-06-30 | 0.00 | 0.00 | 0.00 | PASS |
| Quarters add back to year to date (largest gap, any account) | 2026-09-30 | 0.00 | -0.00 | -0.00 | PASS |
| Account 2600 = term loan + revolver - unamortized fees | 2025-03-31 | 200,750,000.00 | 200,750,000.00 | 0.00 | PASS |
| Account 1000 = unrestricted + restricted cash | 2025-03-31 | 35,000,000.00 | 35,000,000.00 | 0.00 | PASS |
| Interest expense 7000 for the quarter = cash interest + fee amortization | 2025-03-31 | 3,984,500.00 | 3,984,500.00 | 0.00 | PASS |
| Account 2600 = term loan + revolver - unamortized fees | 2025-06-30 | 197,612,500.00 | 197,612,500.00 | 0.00 | PASS |
| Account 1000 = unrestricted + restricted cash | 2025-06-30 | 33,000,000.00 | 33,000,000.00 | 0.00 | PASS |
| Interest expense 7000 for the quarter = cash interest + fee amortization | 2025-06-30 | 3,927,984.38 | 3,927,984.38 | 0.00 | PASS |
| Account 2600 = term loan + revolver - unamortized fees | 2025-09-30 | 194,475,000.00 | 194,475,000.00 | 0.00 | PASS |
| Account 1000 = unrestricted + restricted cash | 2025-09-30 | 37,000,000.00 | 37,000,000.00 | 0.00 | PASS |
| Interest expense 7000 for the quarter = cash interest + fee amortization | 2025-09-30 | 3,871,468.75 | 3,871,468.75 | 0.00 | PASS |
| Account 2600 = term loan + revolver - unamortized fees | 2025-12-31 | 193,337,500.00 | 193,337,500.00 | 0.00 | PASS |
| Account 1000 = unrestricted + restricted cash | 2025-12-31 | 40,000,000.00 | 40,000,000.00 | 0.00 | PASS |
| Interest expense 7000 for the quarter = cash interest + fee amortization | 2025-12-31 | 3,849,203.12 | 3,849,203.12 | 0.00 | PASS |
| Account 2600 = term loan + revolver - unamortized fees | 2026-03-31 | 190,200,000.00 | 190,200,000.00 | 0.00 | PASS |
| Account 1000 = unrestricted + restricted cash | 2026-03-31 | 34,000,000.00 | 34,000,000.00 | 0.00 | PASS |
| Interest expense 7000 for the quarter = cash interest + fee amortization | 2026-03-31 | 3,792,687.50 | 3,792,687.50 | 0.00 | PASS |
| Account 2600 = term loan + revolver - unamortized fees | 2026-06-30 | 197,062,500.00 | 197,062,500.00 | 0.00 | PASS |
| Account 1000 = unrestricted + restricted cash | 2026-06-30 | 28,000,000.00 | 28,000,000.00 | 0.00 | PASS |
| Interest expense 7000 for the quarter = cash interest + fee amortization | 2026-06-30 | 3,907,421.88 | 3,907,421.88 | 0.00 | PASS |
| Account 2600 = term loan + revolver - unamortized fees | 2026-09-30 | 199,925,000.00 | 199,925,000.00 | 0.00 | PASS |
| Account 1000 = unrestricted + restricted cash | 2026-09-30 | 26,500,000.00 | 26,500,000.00 | 0.00 | PASS |
| Interest expense 7000 for the quarter = cash interest + fee amortization | 2026-09-30 | 3,953,656.25 | 3,953,656.25 | 0.00 | PASS |

### Rollforward notes for the reviewer

| Check | Period | Ledger / expected | Schedule / actual | Difference | Status |
|---|---|---:|---:|---:|---|
| Unamortized fees fall by the quarter's fee amortization | 2025-06-30 | 1,150,000.00 | 1,200,000.00 | 50,000.00 | FAIL |
| Term loan falls by scheduled principal paid | 2025-06-30 | 188,812,500.00 | 188,812,500.00 | 0.00 | PASS |
| Finance leases = last quarter + lease-financed capex - 100K paydown | 2025-06-30 | 2,300,000.00 | 2,300,000.00 | 0.00 | PASS |
| Unamortized fees fall by the quarter's fee amortization | 2025-09-30 | 1,100,000.00 | 1,150,000.00 | 50,000.00 | FAIL |
| Term loan falls by scheduled principal paid | 2025-09-30 | 187,625,000.00 | 187,625,000.00 | 0.00 | PASS |
| Finance leases = last quarter + lease-financed capex - 100K paydown | 2025-09-30 | 2,200,000.00 | 2,200,000.00 | 0.00 | PASS |
| Unamortized fees fall by the quarter's fee amortization | 2025-12-31 | 1,050,000.00 | 1,100,000.00 | 50,000.00 | FAIL |
| Term loan falls by scheduled principal paid | 2025-12-31 | 186,437,500.00 | 186,437,500.00 | 0.00 | PASS |
| Finance leases = last quarter + lease-financed capex - 100K paydown | 2025-12-31 | 2,100,000.00 | 2,100,000.00 | 0.00 | PASS |
| Unamortized fees fall by the quarter's fee amortization | 2026-03-31 | 1,000,000.00 | 1,050,000.00 | 50,000.00 | FAIL |
| Term loan falls by scheduled principal paid | 2026-03-31 | 185,250,000.00 | 185,250,000.00 | 0.00 | PASS |
| Finance leases = last quarter + lease-financed capex - 100K paydown | 2026-03-31 | 2,600,000.00 | 2,000,000.00 | -600,000.00 | FAIL |
| Unamortized fees fall by the quarter's fee amortization | 2026-06-30 | 950,000.00 | 1,000,000.00 | 50,000.00 | FAIL |
| Term loan falls by scheduled principal paid | 2026-06-30 | 184,062,500.00 | 184,062,500.00 | 0.00 | PASS |
| Finance leases = last quarter + lease-financed capex - 100K paydown | 2026-06-30 | 1,900,000.00 | 1,900,000.00 | 0.00 | PASS |
| Unamortized fees fall by the quarter's fee amortization | 2026-09-30 | 900,000.00 | 950,000.00 | 50,000.00 | FAIL |
| Term loan falls by scheduled principal paid | 2026-09-30 | 182,875,000.00 | 182,875,000.00 | 0.00 | PASS |
| Finance leases = last quarter + lease-financed capex - 100K paydown | 2026-09-30 | 2,700,000.00 | 1,800,000.00 | -900,000.00 | FAIL |
| Account 2700 credit balance is at least the finance leases | 2025-03-31 | 2,400,000.00 | -26,262,740.00 | -28,662,740.00 | FAIL |
| Account 2700 credit balance is at least the finance leases | 2025-06-30 | 2,300,000.00 | -24,507,031.87 | -26,807,031.87 | FAIL |
| Account 2700 credit balance is at least the finance leases | 2025-09-30 | 2,200,000.00 | -17,594,375.62 | -19,794,375.62 | FAIL |
| Account 2700 credit balance is at least the finance leases | 2025-12-31 | 2,100,000.00 | -13,766,961.25 | -15,866,961.25 | FAIL |
| Account 2700 credit balance is at least the finance leases | 2026-03-31 | 2,000,000.00 | -12,473,418.75 | -14,473,418.75 | FAIL |
| Account 2700 credit balance is at least the finance leases | 2026-06-30 | 1,900,000.00 | -21,918,778.12 | -23,818,778.12 | FAIL |
| Account 2700 credit balance is at least the finance leases | 2026-09-30 | 1,800,000.00 | -10,227,539.37 | -12,027,539.37 | FAIL |
| Retained earnings at 2026-03-31 = 2025-12-31 balance + 2025 net income | 2026-03-31 | 74,147,461.25 | 74,147,461.25 | 0.00 | PASS |
| ADJ-01 (Severance for content operations reorganization) is backed by account 6000 | 2025-12-31 | 1,400,000.00 | 32,830,000.00 | 31,430,000.00 | PASS |
| ADJ-02 (Write-down of two unreleased original titles (non-cash)) is backed by account 5000 | 2026-03-31 | 2,000,000.00 | 91,512,500.00 | 89,512,500.00 | PASS |
| ADJ-03 (Northbeam Audio acquisition legal and diligence fees) is backed by account 6500 | 2026-06-30 | 1,100,000.00 | 3,986,000.00 | 2,886,000.00 | PASS |
| ADJ-04 (Brand launch campaign for the ad-supported tier) is backed by account 6200 | 2026-06-30 | 1,500,000.00 | 18,335,000.00 | 16,835,000.00 | PASS |
| ADJ-05 (Kestrel Media acquisition advisory fees (closed Oct 1, 2026)) is backed by account 6500 | 2026-09-30 | 900,000.00 | 5,018,000.00 | 4,118,000.00 | PASS |
| ADJ-06 (Northbeam integration costs) is backed by account 6000 | 2026-09-30 | 1,600,000.00 | 38,210,000.00 | 36,610,000.00 | PASS |
| ADJ-08 (Gain on sale of studio equipment) is backed by account 7100 | 2026-09-30 | -800,000.00 | -1,400,000.00 | -600,000.00 | PASS |
| ADJ-10 (Content amortization (non-cash)) is backed by account 5000 | 2026-09-30 | 88,000,000.00 | 98,827,500.00 | 10,827,500.00 | PASS |
