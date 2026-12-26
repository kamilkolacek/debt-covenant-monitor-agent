# EBITDA bridge, Test Period ending 2026-09-30

Four quarters ending 2025-12-31 to 2026-09-30. Amounts in USD. Add-back calls: examples/sample-run/approved_adjustments.csv, approved by Demo Reviewer.

## Net income to reported EBITDA

| Line | Clause | Amount |
|---|---|---:|
| Net income |  | 11,781,163.75 |
| Interest expense (7000) | (a) | 15,502,968.75 |
| Income tax expense (8000) | (b) | 3,720,367.50 |
| Depreciation and amortization (6700) | (d) | 9,880,000.00 |
| Stock-based compensation (6100) | (e) | 8,100,000.00 |
| **Reported EBITDA** | | **48,984,500.00** |

## Add-backs

| ID | Description | Proposed | Call | Clause | Counted | Note |
|---|---|---:|---|---|---:|---|
| ADJ-01 | Severance for content operations reorganization | 1,400,000.00 | allow | (h) restructuring and synergies, 10% cap | 1,400,000.00 | Clause (h) covers "restructuring, severance, integration and business optimization costs"; the 10% cap applies |
| ADJ-02 | Write-down of two unreleased original titles (non-cash) | 2,000,000.00 | allow | (e) non-cash charge | 2,000,000.00 | Clause (e) covers "non-cash charges, including ... impairment or write-down of assets" |
| ADJ-03 | Northbeam Audio acquisition legal and diligence fees | 1,100,000.00 | allow | (g) acquisition costs, $2.5M cap | 1,100,000.00 | Clause (g) covers "fees, costs and expenses incurred in connection with any Permitted Acquisition"; $2.5M cap |
| ADJ-04 | Brand launch campaign for the ad-supported tier | 1,500,000.00 | reject | none | 0.00 | rejected: No clause covers ordinary marketing; a launch campaign is not "restructuring" or "business optimization" under (h) nor a non-cash charge under (e) |
| ADJ-05 | Kestrel Media acquisition advisory fees (closed Oct 1, 2026) | 900,000.00 | allow | (g) acquisition costs, $2.5M cap | 900,000.00 | Clause (g) covers deal costs "whether or not consummated"; Kestrel closed after the test date, so confirm it is a Permitted Acquisition |
| ADJ-06 | Northbeam integration costs | 1,600,000.00 | allow | (h) restructuring and synergies, 10% cap | 1,600,000.00 | Clause (h) covers "integration ... costs"; the 10% cap applies |
| ADJ-07 | Run-rate cost synergies from Northbeam, expected within 12 months | 3,000,000.00 | allow | (h) restructuring and synergies, 10% cap | 3,000,000.00 | Clause (h) allows synergies "projected in good faith to be realized within 12 months ... net of savings actually realized"; needs management support |
| ADJ-08 | Gain on sale of studio equipment | -800,000.00 | allow | (f) non-recurring gain, deducted | -800,000.00 | Clause (f) deducts "gains on the sale of assets outside the ordinary course" |
| ADJ-09 | Northbeam Audio EBITDA before acquisition (Oct 1, 2025 to Jun 30, 2026) | 2,100,000.00 | allow | Pro Forma Basis | 2,100,000.00 | The definition is calculated "on a Pro Forma Basis as if the acquired business had been owned from the first day of that Test Period" |
| ADJ-10 | Content amortization (non-cash) | 88,000,000.00 | reject | none | 0.00 | rejected: Clause (d) adds back D&A "but excluding amortization of content assets, which is an operating cost"; clause (e) cannot add it back either |

## From reported to Adjusted EBITDA

| Step | Amount |
|---|---:|
| Reported EBITDA | 48,984,500.00 |
| (e) other non-cash charges | 2,000,000.00 |
| (f) non-recurring gains deducted | -800,000.00 |
| (g) acquisition costs (2,000,000.00 proposed, cap 2,500,000) | 2,000,000.00 |
| Pro forma EBITDA of acquired businesses | 2,100,000.00 |
| **Subtotal before clause (h)** | **54,284,500.00** |
| (h) bucket: 6,000,000.00 proposed, cap 10% = 5,428,450.00 | 5,428,450.00 |
| **Consolidated Adjusted EBITDA** | **59,712,950.00** |

The 10% cap trims the clause (h) bucket by 571,550.00.
