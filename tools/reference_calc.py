"""Run: python3 tools/reference_calc.py data. Reference covenant calculation that writes the answer keys."""
import csv, sys
D = sys.argv[1]
def rd(n): return list(csv.DictReader(open(f"{D}/{n}")))
tb = rd("trial_balance_lumina_ytd.csv"); debt = {r["period_end"]:r for r in rd("debt_schedule.csv")}
cc = {r["period_end"]:r for r in rd("cash_and_capex.csv")}
Q = ["2025-03-31","2025-06-30","2025-09-30","2025-12-31","2026-03-31","2026-06-30","2026-09-30"]
ytd = {}
for r in tb:
    ytd.setdefault(r["period_end"],{})[r["account_id"]] = float(r["debit"])-float(r["credit"])
def qtr(i):
    cur = ytd[Q[i]]
    if Q[i].endswith("03-31"): return cur
    prev = ytd[Q[i-1]]
    return {k: cur.get(k,0)-(prev.get(k,0) if int(k)>=4000 else 0) for k in cur}
QA = [qtr(i) for i in range(7)]
def ebitda_rep(a):
    ni = -sum(v for k,v in a.items() if int(k)>=4000)
    return ni + a["7000"] + a["8000"] + a["6700"] + a["6100"], ni
adj = rd("ebitda_adjustments_proposed.csv")
CALL = {"ADJ-01":"capped","ADJ-02":"non_cash","ADJ-03":"transaction","ADJ-04":None,"ADJ-05":"transaction","ADJ-06":"capped","ADJ-07":"capped","ADJ-08":"gain","ADJ-09":"pro_forma","ADJ-10":None}
res = []
for i in range(3,7):
    win = Q[i-3:i+1]
    rep = sum(ebitda_rep(QA[j])[0] for j in range(i-3,i+1))
    b = {"non_cash":0,"transaction":0,"capped":0,"gain":0,"pro_forma":0}
    for a in adj:
        c = CALL[a["adjustment_id"]]
        if not c: continue
        if c=="pro_forma" and a["period_end"]!=Q[i]: continue
        if a["period_end"] in win: b[c]+=float(a["amount"])
    trans = min(b["transaction"], 2_500_000)
    pre = rep + b["non_cash"] + trans + b["gain"] + b["pro_forma"]
    capped = min(b["capped"], 0.10*pre)
    e = pre + capped
    d = debt[Q[i]]; c = cc[Q[i]]
    unr = float(c["unrestricted_cash"])
    gross = float(d["term_loan_principal"])+float(d["revolver_drawn"])+float(d["finance_lease_liabilities"])
    net = gross - min(unr, 25_000_000)
    ci = sum(float(debt[q]["cash_interest_paid"]) for q in win)
    prin = sum(float(debt[q]["scheduled_principal_paid"]) for q in win)
    capex_unf = sum(float(cc[q]["capex_total"])-float(cc[q]["capex_financed"]) for q in win)
    tax = sum(float(cc[q]["cash_taxes_paid"]) for q in win); rp = sum(float(cc[q]["restricted_payments"]) for q in win)
    fccr = (e - capex_unf - tax - rp)/(ci+prin)
    liq = unr + 75e6 - float(d["revolver_drawn"]) - float(d["letters_of_credit"])
    lev_max = 3.50
    res.append(dict(period=Q[i], reported=rep, capped_bucket=b["capped"], capped_allowed=capped, adj_ebitda=e, net_debt=net,
        leverage=net/e, lev_max=lev_max, icr=e/ci, fccr=fccr, liquidity=liq))
for r in res:
    print(r["period"], f'rep {r["reported"]/1e6:.2f} adj {r["adj_ebitda"]/1e6:.2f} cappedbucket {r["capped_bucket"]/1e6:.2f}->{r["capped_allowed"]/1e6:.2f} netdebt {r["net_debt"]/1e6:.1f} lev {r["leverage"]:.2f} icr {r["icr"]:.2f} fccr {r["fccr"]:.2f} liq {r["liquidity"]/1e6:.1f}')
# capex FY
fy26 = sum(float(cc[q]["capex_total"]) for q in Q[4:]); fy25 = sum(float(cc[q]["capex_total"]) for q in Q[:4])
print("capex fy25", fy25/1e6, "fy26 ytd", fy26/1e6, "cap fy26", (22e6+0.5*max(20e6-fy25,0))/1e6)
# forecast
fc = rd("forecast_quarterly.csv"); FCROWS=[]
for sc in ("base","downside"):
    rows=[r for r in fc if r["scenario"]==sc]
    hist = [ebitda_rep(QA[j])[0] for j in range(4,7)]  # 26Q1..Q3 reported
    hist_add = {Q[4]:2_000_000, Q[5]:1_100_000, Q[6]:900_000-800_000+1_600_000+3_000_000}  # allowed adds by quarter (uncapped)
    seq = [(Q[4],hist[0],2_000_000,0,0),(Q[5],hist[1],1_100_000,0,0),(Q[6],hist[2],900_000-800_000,4_600_000,0)]
    for r in rows: seq.append((r["period_end"],float(r["reported_ebitda"]),0,float(r["expected_addbacks"]),float(r["pro_forma_acquired_ebitda"])))
    for k,r in enumerate(rows):
        w = seq[k:k+4]
        pre = sum(x[1]+x[2] for x in w) + float(r["pro_forma_acquired_ebitda"])
        capb = sum(x[3] for x in w); e = pre + min(capb, 0.10*pre)
        q=r["period_end"]; unr=float(r["unrestricted_cash"])
        net = float(r["term_loan_principal"])+float(r["revolver_drawn"])+float(r["finance_lease_liabilities"]) - min(unr,25e6)
        lm = 3.25 if q>="2027-06-30" else 3.50
        FCROWS.append([sc,q,f"{e:.2f}",f"{net:.2f}",f"{net/e:.4f}",lm,"breach" if net/e>lm else ("tight" if (lm-net/e)/lm<0.10 else "pass"),f"{(lm-net/e)/lm*100:.1f}"])
        print(sc,q,f"adj {e/1e6:.2f} net {net/1e6:.1f} lev {net/e:.2f} vs {lm} liq {(unr+75e6-float(r['revolver_drawn'])-3.5e6)/1e6:.1f}")
# ---- write answer keys
import os
with open(f"{D}/answer_key_covenants.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["period_end","covenant_id","actual","threshold","comparator","status","headroom_pct"])
    for r in res:
        for cid,val,thr,cmp in (("LEV",r["leverage"],3.50,"max"),("ICR",r["icr"],3.00,"min"),("FCCR",r["fccr"],1.25,"min"),("LIQ",r["liquidity"],25e6,"min")):
            hr = (thr-val)/thr if cmp=="max" else (val-thr)/thr
            st = "breach" if hr<0 else ("tight" if hr<0.10 else "pass")
            w.writerow([r["period"],cid,f"{val:.4f}" if cid!="LIQ" else f"{val:.2f}",thr if cid!="LIQ" else "25000000.00",cmp,st,f"{hr*100:.1f}"])
    w.writerow(["2026-12-31","CAPEX",f"{fy26+4.6e6:.2f}","24000000.00","max","tight",f"{(24e6-fy26-4.6e6)/24e6*100:.1f}"])
    w.writerow(["2026-09-30","EBITDA",f"{res[-1]['adj_ebitda']:.2f}","","","",""])
    w.writerow(["2026-09-30","NET_DEBT",f"{res[-1]['net_debt']:.2f}","","","",""])
r=res[-1]
print("naive no addbacks lev", r["net_debt"]/r["reported"])
print("accept all mgmt (no cap, launch in)", r["net_debt"]/(r["adj_ebitda"]+1.5e6+(6.0e6-r["capped_allowed"])))
print("op leases in debt", (r["net_debt"]+13.2e6)/r["adj_ebitda"])
print("restricted cash netted", (r["net_debt"]-2.5e6)/r["adj_ebitda"])
print("ebitda to breach 3.50:", r["adj_ebitda"]-r["net_debt"]/3.5, "debt capacity", 3.5*r["adj_ebitda"]-r["net_debt"])
print("FCCR comps", )

with open(f"{D}/answer_key_forecast.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["scenario","period_end","adj_ebitda_ltm","net_debt","leverage","max_leverage","status","headroom_pct"]); w.writerows(FCROWS)
