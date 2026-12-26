"""Run: python3 tools/make_sample_data.py data. Generates synthetic sample data for the debt covenant monitor (Lumina Streaming Co.)."""
import csv, os, sys
OUT = sys.argv[1]
Q = ["2025-03-31","2025-06-30","2025-09-30","2025-12-31","2026-03-31","2026-06-30","2026-09-30"]
rev = [52.0e6,54.5e6,57.0e6,61.0e6,60.0e6,62.5e6,68.0e6]
# one-off items recorded in the ledger (dollars) by quarter index
oneoff = {  # (quarter idx, account, amount, description)
 "sev":   (3,"6000",1_400_000),
 "impair":(4,"5000",2_000_000),
 "nb_tx": (5,"6500",1_100_000),
 "launch":(5,"6200",1_500_000),
 "ks_tx": (6,"6500",  900_000),
 "integ": (6,"6000",1_600_000),
}
gain_q3 = 800_000
def pl(i):
    r = rev[i]
    a = {
     "4000": r*0.62, "4100": r*0.28, "4200": r*0.08, "4900": r*0.02,
     "5000": r*0.385, "5100": r*0.06, "5200": r*0.025,
     "6000": r*0.14, "6050": r*0.03, "6100": 1_800_000 + 50_000*i, "6200": r*0.07,
     "6300": r*0.02, "6400": r*0.015, "6500": r*0.012, "6600": r*0.006,
     "6700": 2_200_000 + 60_000*i, "6800": r*0.004, "6900": r*0.01,
    }
    for k,(qi,acct,amt) in oneoff.items():
        if qi==i: a[acct]+=amt
    # interest: term loan + revolver + 25k/qtr financing-fee amortization (non-cash)
    tl = TL[i]; rv = RV[i]
    cash_int = tl*0.075/4 + rv*0.0725/4 + (75e6-rv-LC)*0.004/4
    a["7000"] = cash_int + 100_000 + FL_INT
    a["7100"] = -(150_000 + (gain_q3 if i==6 else 0))   # credit = income
    pbt = sum(a[k] for k in ("4000","4100","4200","4900")) - sum(v for k,v in a.items() if k[0] in "567" and k!="7100") - a["7100"]
    a["8000"] = max(pbt,0)*0.24
    return {k:round(v,2) for k,v in a.items()}, round(cash_int,2)
TL = [190e6 - 1_187_500*i for i in range(7)]            # 2.5%/yr amortization, paid each quarter
RV = [12e6,10e6,8e6,8e6,6e6,14e6,18e6]                  # revolver drawn (Q2/Q3 2026 draw for Northbeam, closed Jul 1 2026)
LC = 3_500_000
FL = [2_400_000,2_300_000,2_200_000,2_100_000,2_000_000,1_900_000,1_800_000]  # finance leases (in 2700)
FL_INT = 45_000
CASH_UNR = [31e6,29e6,33e6,36e6,30e6,24e6,22.5e6]
CASH_RES = [4e6]*7                                       # restricted cash held for content guarantees
CAPEX = [4.0e6,4.2e6,3.8e6,4.0e6,5.6e6,6.3e6,7.1e6]
CAPEX_FIN = [0,0,0,0,0.6e6,0,0.9e6]                      # financed by finance leases
TAX_PAID = [1.6e6,1.7e6,1.8e6,2.2e6,1.9e6,1.6e6,2.0e6]
DIVS = [0,0,0,0,0,0,0]
P = [pl(i) for i in range(7)]
# Lumina's standard chart (the same 47 accounts as coa-mapping-agent's data/target_coa.csv)
NAMES = {
    "1000": 'Cash and cash equivalents',
    "1100": 'Accounts receivable',
    "1150": 'Allowance for doubtful accounts',
    "1200": 'Unbilled receivables',
    "1300": 'Prepaid expenses',
    "1350": 'Other current assets',
    "1400": 'Content assets',
    "1500": 'Property and equipment',
    "1550": 'Accumulated depreciation',
    "1600": 'Intangible assets',
    "1650": 'Accumulated amortization',
    "1700": 'Goodwill',
    "1800": 'Operating lease right-of-use assets',
    "1900": 'Other non-current assets',
    "2000": 'Accounts payable',
    "2100": 'Accrued expenses',
    "2150": 'Accrued payroll and benefits',
    "2200": 'Deferred revenue',
    "2300": 'Sales tax payable',
    "2350": 'Income taxes payable',
    "2400": 'Content liabilities',
    "2500": 'Operating lease liabilities',
    "2600": 'Long-term debt',
    "2700": 'Other liabilities',
    "3000": 'Paid-in capital',
    "3100": 'Retained earnings',
    "4000": 'Subscription revenue',
    "4100": 'Advertising revenue',
    "4200": 'Licensing revenue',
    "4900": 'Other revenue',
    "5000": 'Content costs and royalties',
    "5100": 'Hosting and delivery',
    "5200": 'Payment processing fees',
    "6000": 'Salaries and wages',
    "6050": 'Payroll taxes and benefits',
    "6100": 'Stock-based compensation',
    "6200": 'Marketing and advertising',
    "6300": 'Software and subscriptions',
    "6400": 'Rent and facilities',
    "6500": 'Professional fees',
    "6600": 'Travel and entertainment',
    "6700": 'Depreciation and amortization',
    "6800": 'Bad debt expense',
    "6900": 'Other operating expenses',
    "7000": 'Interest expense',
    "7100": 'Other income and expense, net',
    "8000": 'Income tax expense',
}
names = {k: (v,) for k, v in NAMES.items()}
# ---- trial balances: YTD P&L, cumulative balance sheet; account 2700 is the plug kept positive by design
os.makedirs(OUT, exist_ok=True)
rows=[]; re_open = 61_250_000.00
for i,q in enumerate(Q):
    yr_start = 0 if q.startswith("2025") else 4
    ytd = {}
    for j in range(yr_start, i+1):
        for k,v in P[j][0].items(): ytd[k]=ytd.get(k,0)+v
    if q.startswith("2026"):
        fy25 = {}
        for j in range(0,4):
            for k,v in P[j][0].items(): fy25[k]=fy25.get(k,0)+v
        ni25 = sum(fy25[k] for k in ("4000","4100","4200","4900")) - sum(v for k,v in fy25.items() if k not in ("4000","4100","4200","4900"))
        re = re_open + ni25
    else:
        re = re_open
    debt_net = TL[i] + RV[i] - (1_250_000 - 50_000*i)    # TB shows loans net of unamortized financing fees
    nb = 1 if i==6 else 0                                # Northbeam consolidated from Jul 1 2026
    bs = {
     "1000": CASH_UNR[i]+CASH_RES[i], "1100": rev[i]*0.36, "1150": -rev[i]*0.012, "1200": rev[i]*0.05,
     "1300": 3.1e6+0.05e6*i, "1350": 1.2e6, "1400": 212e6+3.0e6*i+nb*1.25e6, "1500": 46e6+sum(CAPEX[:i+1]),
     "1550": -(14e6+sum(2_200_000+60_000*j for j in range(i+1))*0.7), "1600": 21e6+nb*4.0e6,
     "1650": -(6e6+sum(2_200_000+60_000*j for j in range(i+1))*0.3), "1700": 129e6+nb*9.5e6, "1800": 14e6-0.3e6*i, "1900": 2.1e6,
     "2000": -rev[i]*0.15, "2100": -rev[i]*0.09, "2150": -rev[i]*0.06, "2200": -rev[i]*0.33, "2300": -1.9e6, "2350": -1.2e6,
     "2400": -rev[i]*0.22, "2500": -(15e6-0.3e6*i), "2600": -debt_net, "3000": -165e6, "3100": -re,
    }
    # Revenue is held as a positive number above, so it flips to a credit here.
    # 7100 is already held as a credit (negative = income), so it must NOT flip.
    pl_net = sum(-v if k in ("4000","4100","4200","4900") else v for k,v in ytd.items())
    s = sum(bs.values()) + pl_net
    bs["2700"] = -s       # finance leases + other liabilities
    for k,v in {**bs, **ytd}.items():
        v = round(v if k not in ("4000","4100","4200","4900") else -v, 2) if k in ytd else round(v,2)
        rows.append([ "LUM","Lumina Streaming Co. (consolidated)", q, "USD", k, names[k][0], f"{max(v,0):.2f}", f"{max(-v,0):.2f}"])
    print(q, round(bs["2700"]), "net income ytd", round(-pl_net))
with open(f"{OUT}/trial_balance_lumina_ytd.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["entity_id","entity_name","period_end","currency","account_id","account_name","debit","credit"]); w.writerows(rows)
# ---- debt and liquidity detail
with open(f"{OUT}/debt_schedule.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["period_end","term_loan_principal","revolver_commitment","revolver_drawn","letters_of_credit","finance_lease_liabilities","unamortized_financing_fees","cash_interest_paid","scheduled_principal_paid","financing_fee_amortization"])
    for i,q in enumerate(Q):
        w.writerow([q,f"{TL[i]:.2f}","75000000.00",f"{RV[i]:.2f}",f"{LC:.2f}",f"{FL[i]:.2f}",f"{1_250_000-50_000*i:.2f}",f"{P[i][1]+FL_INT:.2f}","1187500.00","100000.00"])
with open(f"{OUT}/cash_and_capex.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["period_end","unrestricted_cash","restricted_cash","capex_total","capex_financed","cash_taxes_paid","restricted_payments"])
    for i,q in enumerate(Q):
        w.writerow([q,f"{CASH_UNR[i]:.2f}",f"{CASH_RES[i]:.2f}",f"{CAPEX[i]:.2f}",f"{CAPEX_FIN[i]:.2f}",f"{TAX_PAID[i]:.2f}",f"{DIVS[i]:.2f}"])
# ---- management's proposed EBITDA adjustments (Claude classifies these; answer key says the right call)
ADJ = [
 # id, period_end, description as written by management, ledger account, amount, right_call, bucket, reason
 ("ADJ-01","2025-12-31","Severance for content operations reorganization","6000",1_400_000,"allow","capped","Restructuring and severance, inside the capped bucket"),
 ("ADJ-02","2026-03-31","Write-down of two unreleased original titles (non-cash)","5000",2_000_000,"allow","non_cash","Non-cash impairment charge, clause (e)"),
 ("ADJ-03","2026-06-30","Northbeam Audio acquisition legal and diligence fees","6500",1_100_000,"allow","transaction","Transaction costs for a Permitted Acquisition, clause (g)"),
 ("ADJ-04","2026-06-30","Brand launch campaign for the ad-supported tier","6200",1_500_000,"reject","none","Ordinary marketing; no clause permits it"),
 ("ADJ-05","2026-09-30","Kestrel Media acquisition advisory fees (closed Oct 1, 2026)","6500",900_000,"allow","transaction","Transaction costs for a Permitted Acquisition, clause (g)"),
 ("ADJ-06","2026-09-30","Northbeam integration costs","6000",1_600_000,"allow","capped","Integration costs, inside the capped bucket"),
 ("ADJ-07","2026-09-30","Run-rate cost synergies from Northbeam, expected within 12 months","n/a",3_000_000,"allow","capped","Projected synergies, inside the capped bucket; the cap trims the bucket"),
 ("ADJ-08","2026-09-30","Gain on sale of studio equipment","7100",-800_000,"allow","gain","Non-recurring gain must be deducted, clause (f)"),
 ("ADJ-09","2026-09-30","Northbeam Audio EBITDA before acquisition (Oct 1, 2025 to Jun 30, 2026)","n/a",2_100_000,"allow","pro_forma","Pro forma EBITDA of an acquired business for the part of the test period before closing"),
 ("ADJ-10","2026-09-30","Content amortization (non-cash)","5000",88_000_000,"reject","none","Content amortization is an operating cost under the definition; only clause (d) D&A is added back"),
]
with open(f"{OUT}/ebitda_adjustments_proposed.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["adjustment_id","period_end","description","ledger_account","amount"])
    for a in ADJ: w.writerow([a[0],a[1],a[2],a[3],f"{a[4]:.2f}"])
# ---- forecast from the planning model (base and downside), quarters after the last test date
FC = []
fq = ["2026-12-31","2027-03-31","2027-06-30","2027-09-30"]
base_ebitda = [14.0e6,13.2e6,13.6e6,14.8e6]   # reported EBITDA before agreement add-backs, includes Kestrel from Oct 1 2026
down_ebitda = [13.0e6,11.6e6,11.8e6,13.2e6]
for sc, e in (("base",base_ebitda),("downside",down_ebitda)):
    tl = TL[6]; rv0 = 33e6; cash = [21e6,23e6,24.5e6,27e6] if sc=="base" else [19e6,18e6,17.5e6,19e6]
    for k,q in enumerate(fq):
        tl -= 1_187_500; rv = rv0 - (2e6*k if sc=="base" else 1e6*k)
        cash_int = tl*0.075/4 + rv*0.0725/4 + (75e6-rv-LC)*0.004/4 + FL_INT
        FC.append([sc,q,f"{e[k]:.2f}",f"{(1.2e6 if k<2 else 0.4e6):.2f}", f"{(3.8e6 if k==0 else 2.3e6 if k==1 else 0.9e6 if k==2 else 0):.2f}",
                   f"{cash_int:.2f}","1187500.00",f"{(4.6e6 if k==0 else 5.5e6):.2f}",f"{1.8e6:.2f}","0.00",f"{tl:.2f}",f"{rv:.2f}",f"{LC:.2f}",f"{1.7e6-0.1e6*k:.2f}",f"{cash[k]:.2f}"])
with open(f"{OUT}/forecast_quarterly.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["scenario","period_end","reported_ebitda","expected_addbacks","pro_forma_acquired_ebitda","cash_interest","scheduled_principal","capex_unfinanced","cash_taxes","restricted_payments","term_loan_principal","revolver_drawn","letters_of_credit","finance_lease_liabilities","unrestricted_cash"])
    w.writerows(FC)
print("ok")

with open(f"{OUT}/answer_key_adjustments.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["adjustment_id","right_call","bucket","reason"])
    for a in ADJ: w.writerow([a[0],a[5],a[6],a[7]])
