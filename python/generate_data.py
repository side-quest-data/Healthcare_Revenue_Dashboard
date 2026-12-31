"""Generate reproducible, fictional claim snapshots. Python standard library only."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
AS_OF = date(2025, 12, 31)
START = date(2024, 1, 1)
N = 20_000
rng = random.Random(42)

payers = [(1, "Medicare", .10, .59), (2, "Medicaid", .17, .46),
          (3, "Commercial A", .07, .76), (4, "Commercial B", .13, .67),
          (5, "Self Pay", .03, .92)]
departments = [(1, "Emergency", 1650), (2, "Cardiology", 4200),
               (3, "Orthopedics", 3400), (4, "Radiology", 850),
               (5, "Primary Care", 290), (6, "Surgery", 7800)]
reasons = [(0, "Not initially denied"), (1, "Eligibility"), (2, "Authorization"),
           (3, "Coding"), (4, "Duplicate"), (5, "Timely filing")]

def write(name, header, rows):
    with (DATA / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)

write("dim_payer.csv", ["PayerID", "PayerName"], [(p[0], p[1]) for p in payers])
write("dim_department.csv", ["DepartmentID", "DepartmentName"], [(d[0], d[1]) for d in departments])
write("dim_denial.csv", ["DenialReasonID", "DenialReason"], reasons)
dates = [START + timedelta(days=i) for i in range((AS_OF-START).days+1)]
write("dim_date.csv", ["Date", "Year", "MonthNumber", "YearMonth", "MonthStart"],
      [(d, d.year, d.month, d.strftime("%Y-%m"), d.replace(day=1)) for d in dates])

rows = []
for i in range(1, N+1):
    p = rng.choices(payers, [28, 19, 25, 22, 6])[0]
    d = rng.choices(departments, [24, 14, 13, 19, 22, 8])[0]
    submitted = START + timedelta(days=rng.randrange((AS_OF-START).days+1))
    service = submitted - timedelta(days=rng.randint(1, 21))
    age = (AS_OF - submitted).days
    # integer cents prevent binary floating point accounting drift
    billed = max(5000, round(d[2] * rng.lognormvariate(0, .55) * 100))
    allowed = round(billed * min(.98, max(.25, p[3] + rng.uniform(-.08,.08))))
    # Self-pay records do not undergo insurance denial adjudication
    denied = int(p[0] != 5 and age >= 7 and rng.random() < p[2] + (.04 if d[0] == 1 else 0))
    reason = rng.choices([1,2,3,4,5],[28,29,25,10,8])[0] if denied else 0
    # Aged denials are intentionally harder to resolve, but may eventually pay.
    chance_closed = min(.97, age / 100) * (.72 if denied else .99) * (.82 if p[0] == 5 else 1)
    if rng.random() < chance_closed:
        if denied and rng.random() < .18:
            paid = round(allowed * rng.choice([0,.2,.5]))
            writeoff = allowed - paid
            status = "Closed write-off"
        else:
            paid, writeoff, status = allowed, 0, "Paid"
    else:
        paid = round(allowed * rng.choices([0, .25, .50], weights=[70,15,15])[0])
        writeoff, status = 0, "Open"
    ar = allowed - paid - writeoff
    bucket = "Closed" if ar == 0 else ("0-30" if age <= 30 else "31-60" if age <= 60 else "61-90" if age <= 90 else "91-120" if age <= 120 else "121+")
    money = [f"{x/100:.2f}" for x in (billed, allowed, billed-allowed, paid, writeoff, ar)]
    rows.append([i, service, submitted, AS_OF, p[0], d[0], reason, denied, status, age, bucket, *money])
write("fact_claims.csv", ["ClaimID","ServiceDate","SubmissionDate","SnapshotDate","PayerID","DepartmentID",
      "DenialReasonID","InitiallyDenied","ClaimStatus","AgeDays","AgingBucket","BilledAmount",
      "AllowedAmount","ContractualAdjustment","PaidAmount","WriteOffAmount","OutstandingAmount"], rows)
print(f"Generated {len(rows):,} claims as of {AS_OF}.")
