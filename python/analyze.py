"""Validate and analyze a fixed claim snapshot. Run after generate_data.py."""
from pathlib import Path
import json
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "output"
OUT.mkdir(exist_ok=True)
f = pd.read_csv(DATA / "fact_claims.csv", parse_dates=["SubmissionDate","ServiceDate","SnapshotDate"])
p = pd.read_csv(DATA / "dim_payer.csv")
d = pd.read_csv(DATA / "dim_department.csv")
r = pd.read_csv(DATA / "dim_denial.csv")
dt = pd.read_csv(DATA / "dim_date.csv", parse_dates=["Date"])
assert len(f) == 20_000 and f.ClaimID.is_unique and not f.isna().any().any()
assert (f.ServiceDate <= f.SubmissionDate).all()
assert (f.SubmissionDate <= f.SnapshotDate).all()
assert (f.AgeDays == (f.SnapshotDate-f.SubmissionDate).dt.days).all()
assert f.SubmissionDate.isin(dt.Date).all()
assert f.PayerID.isin(p.PayerID).all() and f.DepartmentID.isin(d.DepartmentID).all()
assert f.DenialReasonID.isin(r.DenialReasonID).all()
assert ((f.DenialReasonID > 0) == (f.InitiallyDenied == 1)).all()
assert (f.loc[f.PayerID == 5, "InitiallyDenied"] == 0).all()
assert (f.loc[f.ClaimStatus != "Open", "OutstandingAmount"] == 0).all()
assert (f.loc[f.ClaimStatus == "Open", "OutstandingAmount"] > 0).all()
for a, b in [(f.BilledAmount, f.AllowedAmount+f.ContractualAdjustment),
             (f.AllowedAmount, f.PaidAmount+f.WriteOffAmount+f.OutstandingAmount)]:
    assert (a.sub(b).abs() < .005).all()
money = ["BilledAmount","AllowedAmount","ContractualAdjustment","PaidAmount","WriteOffAmount","OutstandingAmount"]
assert (f[money] >= 0).all().all()
f = f.merge(p, on="PayerID", validate="many_to_one").merge(d,on="DepartmentID",validate="many_to_one")
for col in money: f[col] = (f[col]*100).round().astype("int64") / 100
insured = f[f.PayerID != 5]
ar = f.OutstandingAmount.sum()
old = f.loc[f.AgeDays > 90,"OutstandingAmount"].sum()
s = {"Claims": len(f), **{c: round(float(f[c].sum()),2) for c in money},
     "InsuredClaims": len(insured), "InitialDenials": int(insured.InitiallyDenied.sum()),
     "InitialDenialRate": float(insured.InitiallyDenied.mean()),
     "CollectionRealization": float(f.PaidAmount.sum()/f.AllowedAmount.sum()),
     "AROver90": round(float(old),2), "AROver90Share": float(old/ar)}
(OUT / "kpis.json").write_text(json.dumps(s, indent=2))
payer = insured.groupby("PayerName").agg(Claims=("ClaimID","size"), InitialDenials=("InitiallyDenied","sum"))
payer["InitialDenialRate"] = payer.InitialDenials/payer.Claims
payer["OutstandingAmount"] = insured.groupby("PayerName").OutstandingAmount.sum()
payer.to_csv(OUT/"payer_summary.csv")
dept = f.groupby("DepartmentName").OutstandingAmount.sum().sort_values(ascending=False)
dept.to_csv(OUT/"department_ar.csv")
buckets = ["0-30","31-60","61-90","91-120","121+"]
aging = f.groupby("AgingBucket").OutstandingAmount.sum().reindex(buckets, fill_value=0)
aging.to_csv(OUT/"aging_summary.csv")
monthly = f.assign(YearMonth=f.SubmissionDate.dt.strftime("%Y-%m")).groupby("YearMonth")[["AllowedAmount","PaidAmount"]].sum()
monthly.to_csv(OUT/"cohort_summary.csv")
# Original static dashboard preview, not a PBIX.
plt.rcParams.update({"font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False,"axes.labelcolor":"#4a5868","xtick.color":"#4a5868","ytick.color":"#4a5868"})
fig = plt.figure(figsize=(16,9), facecolor="#eef3f8")
fig.text(.045,.945,"Revenue cycle performance",fontsize=28,weight="bold",color="#15324b")
fig.text(.045,.905,"Claim submission cohorts  |  24 months  |  Snapshot: Dec 31, 2025  |  Synthetic data",fontsize=12,color="#536b80")
cards = [("Billed",s["BilledAmount"]),("Paid",s["PaidAmount"]),("Outstanding A/R",ar),("Initial denial rate",s["InitialDenialRate"]),("A/R > 90 days share",s["AROver90Share"])]
for i,(lab,val) in enumerate(cards):
    x=.045+i*.184
    ax=fig.add_axes([x,.75,.17,.115]); ax.set_facecolor("white"); ax.set_xticks([]); ax.set_yticks([])
    for spine in ax.spines.values(): spine.set_visible(False)
    ax.text(.06,.7,lab,transform=ax.transAxes,fontsize=12,color="#536b80")
    ax.text(.06,.18,f"${val/1e6:.2f}M" if i<3 else f"{val:.1%}",transform=ax.transAxes,fontsize=23,weight="bold",color="#15324b")
ax=fig.add_axes([.075,.40,.50,.27]); ax.set_title("Allowed vs paid by submission cohort",loc="left",weight="bold",pad=12)
ax.plot(monthly.index,monthly.AllowedAmount/1e6,label="Allowed",color="#326a9c",lw=2)
ax.plot(monthly.index,monthly.PaidAmount/1e6,label="Paid",color="#13a59a",lw=2)
ax.set_xticks(range(0,len(monthly),4),monthly.index[::4],rotation=20); ax.set_ylabel("USD (millions)")
ax.legend(frameon=False,loc="upper left",ncol=2,fontsize=9); ax.grid(axis="y",alpha=.2)
ax=fig.add_axes([.66,.40,.29,.27]); ax.set_title("Initial denial rate by payer",loc="left",weight="bold",pad=12)
v=payer.InitialDenialRate.sort_values(); ax.barh(v.index,v*100,color="#d9a048")
ax.set_xlabel("Percent of insured claims"); ax.grid(axis="x",alpha=.2)
ax=fig.add_axes([.075,.075,.43,.24]); ax.set_title("Outstanding A/R by aging bucket",loc="left",weight="bold",pad=10)
ax.bar(aging.index,aging/1e6,color=["#76b9c2"]*3+["#d9a048","#bb6b4e"]); ax.set_ylabel("USD (millions)"); ax.grid(axis="y",alpha=.2)
ax=fig.add_axes([.66,.075,.29,.24]); ax.set_title("Outstanding A/R by department",loc="left",weight="bold",pad=10)
a=dept.sort_values(); ax.barh(a.index,a/1e6,color="#326a9c"); ax.set_xlabel("USD (millions)"); ax.grid(axis="x",alpha=.2)
fig.savefig(OUT/"dashboard_preview.png",dpi=135,bbox_inches="tight",facecolor=fig.get_facecolor())
plt.close(fig)
print(json.dumps(s, indent=2))
print(payer.sort_values("InitialDenialRate",ascending=False))
print(dept)
print(aging)
print("All data validation checks passed.")
