import sqlite3
import random
from datetime import date, timedelta

random.seed(42)

conn = sqlite3.connect("bonds_ledger.db")
cur = conn.cursor()

cur.executescript("""
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS accounts;

CREATE TABLE accounts (
    account_id INTEGER PRIMARY KEY,
    holder_name TEXT NOT NULL,
    holder_age INTEGER NOT NULL,
    account_tier TEXT NOT NULL,
    city TEXT NOT NULL
);

CREATE TABLE transactions (
    txn_id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL,
    bond_type TEXT NOT NULL,
    txn_type TEXT NOT NULL,
    amount_inr INTEGER NOT NULL,
    holding_years REAL NOT NULL,
    status TEXT NOT NULL,
    txn_date TEXT NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(account_id)
);

CREATE INDEX idx_txn_acct_date ON transactions(account_id, txn_date);
""")

names = ["Aarav", "Priya", "Rohan", "Ananya", "Vikram", "Meera", "Karthik", "Sneha", "Arjun", "Divya"]
cities = ["Mumbai", "Pune", "Hyderabad", "Vijayawada", "Bengaluru", "Chennai"]
tiers = ["STANDARD", "PREMIUM", "HNI"]

for i in range(1, 51):
    cur.execute(
        "INSERT INTO accounts VALUES (?, ?, ?, ?, ?)",
        (i, f"{random.choice(names)}_{i}", random.randint(25, 85), random.choice(tiers), random.choice(cities)),
    )

bond_types = ["FRSB_2020", "SOVEREIGN_GOLD", "TAX_FREE_BOND"]
txn_types = ["PURCHASE", "INTEREST_PAYOUT", "PREMATURE_REDEMPTION", "MATURITY_REDEMPTION"]
statuses = ["SETTLED", "SETTLED", "SETTLED", "FAILED", "PENDING"]
start = date(2026, 1, 1)

for t in range(1, 301):
    cur.execute(
        "INSERT INTO transactions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            t,
            random.randint(1, 50),
            random.choice(bond_types),
            random.choice(txn_types),
            random.choice([50000, 150000, 300000, 600000, 1200000]),
            round(random.uniform(1.0, 8.0), 1),
            random.choice(statuses),
            (start + timedelta(days=random.randint(0, 340))).isoformat(),
        ),
    )

conn.commit()
conn.close()

policy_text = """[RULE-1: PREMATURE REDEMPTION LOCK-IN]
Standard bond holders under age 60 are not eligible for premature redemption before completing 7 years.
Senior citizens aged 60 to 69 may redeem prematurely after 6 years of holding.
Senior citizens aged 70 to 79 may redeem prematurely after 5 years of holding.
Super senior citizens aged 80 and above may redeem prematurely after 4 years of holding.

[RULE-2: PREMATURE REDEMPTION PENALTY]
Approved premature redemptions incur a penalty equal to 50% of the last 6 months' interest payout.
No penalty applies to normal maturity redemptions after the full 7-year lock-in period.

[RULE-3: HIGH-VALUE AUDIT THRESHOLD]
Any single transaction of INR 500,000 or more must be flagged for compliance audit review.
Failed transactions above INR 500,000 require escalation within 24 hours.

[RULE-4: FAILED SETTLEMENT SLA]
Failed settlement payouts must be reconciled and re-initiated within T+2 business days.
Pending transactions older than 5 business days must be escalated to Operations.

[RULE-5: NOMINATION AND KYC]
Each bond account may register up to 3 nominees with percentage allocations totaling 100%.
HNI accounts require KYC re-verification every 2 years; Standard and Premium accounts every 5 years.
"""

with open("policy_rules.txt", "w", encoding="utf-8") as f:
    f.write(policy_text.strip())

print("Created bonds_ledger.db (50 accounts, 300 transactions) and policy_rules.txt")