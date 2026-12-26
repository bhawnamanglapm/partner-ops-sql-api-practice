"""
Generates realistic Partner Ops seed data with deliberate, real issues
baked into the raw data (not pre-labeled) -- so the SQL practice is
actually about writing queries that *find* them, not reading answers
off a discrepancies table someone already filled in.

Deliberate issues seeded (on purpose, tracked here for verification):
  - 3 duplicate payouts (same partner, same amount, same date)
  - 4 payouts made after their governing agreement had expired
    (partners 2 and 7 only -- everyone else's agreement safely covers
    their whole payout history)
  - 3 e-agreements stuck in 'sent' for 90+ days, never signed
  - handful of payouts with status 'disputed' or 'failed'
  - exactly 2 payout_request activity entries logged after the
    partner's account went to 'suspended' (partners 5 and 12)
"""
import sqlite3
import random
from datetime import date, timedelta

random.seed(42)  # reproducible

conn = sqlite3.connect("partner_ops.db")
conn.executescript(open("schema.sql").read())
cur = conn.cursor()

TODAY = date(2026, 9, 9)
REGIONS = ["North", "South", "East", "West"]
PARTNER_NAMES = [
    "Aravali Traders", "Bluepeak Finserv", "Coastal Credit Co", "Delta Fincorp",
    "Everest Capital Partners", "Falcon Micro Loans", "Ganges Retail Finance",
    "Harbor Point Lending", "Indus Valley Finserv", "Junction Credit Union",
    "Kaveri Rural Finance", "Lakeside Capital", "Mira Road Microfinance",
    "Northgate Finserv", "Orchid Lending Co", "Pinnacle Credit Partners",
    "Quartz Rural Bank", "Ridgeline Finserv",
]

STUCK_AGREEMENT_PARTNERS = {3, 9, 15}     # sent, never signed
EXPIRED_AGREEMENT_PARTNERS = {2, 7}       # agreement genuinely expired mid-history
SUSPENDED_PARTNERS = {5, 12}              # forced suspended, for the activity-gap scenario

# ---- Partners ----
partners = []
for i, name in enumerate(PARTNER_NAMES, start=1):
    onboarding = date(2023, 1, 1) + timedelta(days=random.randint(0, 700))
    status = "suspended" if i in SUSPENDED_PARTNERS else \
        random.choices(["active", "active", "active", "pending"], k=1)[0]
    partners.append([i, name, random.choice(REGIONS), onboarding.isoformat(), status])

# ---- e_agreements ----
# Track each partner's "valid payout window" so payout generation can
# stay realistic (payouts happen while the agreement covers them).
agreements = []
payout_window = {}   # partner_id -> (earliest_date, latest_valid_date)
agreement_id = 1

for p in partners:
    pid = p[0]
    onboarding = date.fromisoformat(p[3])
    sent = onboarding + timedelta(days=random.randint(1, 10))
    atype = random.choice(["Standard", "Standard", "Premium", "Custom"])

    if pid in STUCK_AGREEMENT_PARTNERS:
        sent = date(2026, 3, 1) + timedelta(days=random.randint(0, 20))  # stuck >90 days by TODAY
        agreements.append([agreement_id, pid, atype, "sent", sent.isoformat(), None, None])
        payout_window[pid] = (sent - timedelta(days=200), sent - timedelta(days=1))  # payouts predate the stuck agreement
        agreement_id += 1
        continue

    signed = sent + timedelta(days=random.randint(2, 14))
    if pid in EXPIRED_AGREEMENT_PARTNERS:
        expiry = date(2026, 2, 15)  # expired earlier this year
        status = "expired"
        payout_window[pid] = (signed, expiry)  # normal payouts must stay inside this
    else:
        expiry = signed + timedelta(days=365 * 3)  # comfortably covers all of 2026
        status = "signed"
        payout_window[pid] = (signed, min(expiry, date(2026, 9, 30)))

    agreements.append([agreement_id, pid, atype, status, sent.isoformat(),
                        signed.isoformat(), expiry.isoformat()])
    agreement_id += 1

cur.executemany("INSERT INTO e_agreements VALUES (?,?,?,?,?,?,?)", agreements)
cur.executemany("INSERT INTO partners VALUES (?,?,?,?,?)", partners)

# ---- payouts ----
payouts = []
payout_id = 1
for p in partners:
    pid = p[0]
    if pid not in payout_window:
        continue
    lo, hi = payout_window[pid]
    if hi <= lo:
        continue
    span = (hi - lo).days
    n_payouts = random.randint(2, 6)
    for _ in range(n_payouts):
        pdate = lo + timedelta(days=random.randint(0, span))
        amount = round(random.uniform(8000, 95000), 2)
        status = random.choices(
            ["completed", "completed", "completed", "pending", "failed", "disputed"],
            weights=[70, 70, 70, 10, 6, 6], k=1
        )[0]
        method = random.choice(["NEFT", "RTGS", "IMPS"])
        ref = f"FIN-{pid:03d}-{payout_id:05d}"
        payouts.append([payout_id, pid, amount, pdate.isoformat(), status, method, ref])
        payout_id += 1

# Inject exactly 3 duplicate payouts (same partner, same amount, same date)
dup_source = [p for p in payouts if p[4] == "completed"][:3]
for src in dup_source:
    payouts.append([payout_id, src[1], src[2], src[3], "completed", src[5], f"FIN-DUP-{payout_id:05d}"])
    payout_id += 1

# Inject exactly 4 late payouts against the now-expired agreements (partners 2, 7)
for pid in EXPIRED_AGREEMENT_PARTNERS:
    for _ in range(2):
        late_date = date(2026, 2, 15) + timedelta(days=random.randint(10, 90))
        payouts.append([payout_id, pid, round(random.uniform(10000, 50000), 2),
                         late_date.isoformat(), "completed", "NEFT", f"FIN-LATE-{payout_id:05d}"])
        payout_id += 1

cur.executemany("INSERT INTO payouts VALUES (?,?,?,?,?,?,?)", payouts)

# ---- activity_logs ----
logs = []
log_id = 1
ACTS_NORMAL = ["login", "agreement_view", "payout_request", "document_upload", "dispute_raised"]
ACTS_SUSPENDED = ["login", "agreement_view"]  # a suspended partner shouldn't normally request payouts

for p in partners:
    pid = p[0]
    acts_pool = ACTS_SUSPENDED if pid in SUSPENDED_PARTNERS else ACTS_NORMAL
    n = random.randint(4, 12)
    for _ in range(n):
        ts = f"2026-{random.randint(1,9):02d}-{random.randint(1,28):02d} {random.randint(8,20):02d}:{random.randint(0,59):02d}:00"
        act = random.choice(acts_pool)
        logs.append([log_id, pid, act, ts, f"{act} event for partner {pid}"])
        log_id += 1

# Inject exactly 2 payout_request activities AFTER suspension (the real anomaly)
for pid in SUSPENDED_PARTNERS:
    logs.append([log_id, pid, "payout_request", "2026-08-15 10:22:00", "payout_request after suspension"])
    log_id += 1

cur.executemany("INSERT INTO activity_logs VALUES (?,?,?,?,?)", logs)

conn.commit()

for t in ["partners", "e_agreements", "payouts", "activity_logs"]:
    n = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    print(f"{t}: {n} rows")

conn.close()
print("done -> partner_ops.db")
