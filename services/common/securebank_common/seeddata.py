"""Deterministic synthetic customers, balances, and transaction history.

Nothing in this module is a real person, account, or payment.
Emails use the reserved .test domain. Phone numbers use the 555 exchange.
"""

from __future__ import annotations

import uuid
from datetime import datetime

NAMESPACE = uuid.UUID("6f0a6c4e-8d1b-4a6e-9c1a-000000000001")


def stable_id(name: str) -> str:
    return str(uuid.uuid5(NAMESPACE, f"securebank:{name}"))


CUSTOMERS = [
    {
        "key": "jordan",
        "email": "jordan.hale@example.test",
        "password": "SecureBank#Demo1",
        "mfa_code": "482913",
        "full_name": "Jordan Hale",
        "phone": "+1-555-0148",
        "role": "customer",
        "address_line": "1200 Demonstration Avenue",
        "city": "Sample Harbor",
        "region": "EX",
        "postal_code": "00001",
    },
    {
        "key": "priya",
        "email": "priya.nair@example.test",
        "password": "SecureBank#Demo1",
        "mfa_code": "193847",
        "full_name": "Priya Nair",
        "phone": "+1-555-0196",
        "role": "customer",
        "address_line": "88 Simulation Row",
        "city": "Sample Harbor",
        "region": "EX",
        "postal_code": "00002",
    },
]

STAFF = [
    {
        "key": "sam",
        "email": "sam.okonkwo@example.test",
        "password": "SecureBank#Ops1",
        "mfa_code": "550192",
        "full_name": "Sam Okonkwo",
        "phone": "+1-555-0130",
        "role": "support",
    },
    {
        "key": "avery",
        "email": "avery.chen@example.test",
        "password": "SecureBank#Audit1",
        "mfa_code": "771264",
        "full_name": "Avery Chen",
        "phone": "+1-555-0174",
        "role": "auditor",
    },
]

ALL_USERS = CUSTOMERS + STAFF

# Opening balance is the position before the first seeded transaction.
# date, direction, cents, description, category, merchant
LEDGERS: dict[str, dict] = {
    "jordan-checking": {
        "user": "jordan",
        "type": "checking",
        "nickname": "Everyday Checking",
        "mask": "4821",
        "opening_cents": 180_000,
        "transactions": [
            ("2026-10-20T13:00:00+00:00", "credit", 320_000, "Payroll — Lumen Field Analytics", "income", "Lumen Field Analytics"),
            ("2026-10-21T16:12:00+00:00", "debit", 8_614, "Bluebird Market", "groceries", "Bluebird Market"),
            ("2026-10-22T11:05:00+00:00", "debit", 4_218, "Harbor Light Utilities", "utilities", "Harbor Light Utilities"),
            ("2026-10-24T08:40:00+00:00", "debit", 1_500, "Northline Transit", "transit", "Northline Transit"),
            ("2026-10-26T19:22:00+00:00", "debit", 6_490, "Cedar & Rye", "dining", "Cedar & Rye"),
            ("2026-10-28T18:02:00+00:00", "debit", 20_000, "ATM withdrawal — 4th Street", "cash", "SecureBank ATM"),
            ("2026-11-03T13:00:00+00:00", "credit", 320_000, "Payroll — Lumen Field Analytics", "income", "Lumen Field Analytics"),
            ("2026-11-04T15:18:00+00:00", "debit", 5_422, "Pine Street Pharmacy", "healthcare", "Pine Street Pharmacy"),
            ("2026-11-06T17:45:00+00:00", "debit", 1_840, "Paper & Co", "shopping", "Paper & Co"),
            ("2026-11-08T09:12:00+00:00", "debit", 9_600, "City of Lakes Water", "utilities", "City of Lakes Water"),
            ("2026-11-11T12:00:00+00:00", "debit", 24_000, "Harbor Apartments — shared rent", "housing", "Harbor Apartments"),
            ("2026-11-14T08:10:00+00:00", "debit", 3_765, "Northline Transit monthly", "transit", "Northline Transit"),
            ("2026-11-17T13:00:00+00:00", "credit", 320_000, "Payroll — Lumen Field Analytics", "income", "Lumen Field Analytics"),
            ("2026-11-18T18:20:00+00:00", "debit", 12_844, "Bluebird Market", "groceries", "Bluebird Market"),
            ("2026-11-20T14:05:00+00:00", "debit", 7_210, "West End Books", "shopping", "West End Books"),
            ("2026-11-22T07:55:00+00:00", "debit", 1_599, "Streamline Media", "entertainment", "Streamline Media"),
            ("2026-11-25T17:30:00+00:00", "debit", 40_000, "ATM withdrawal — 4th Street", "cash", "SecureBank ATM"),
            ("2026-11-28T20:15:00+00:00", "debit", 8_830, "Cedar & Rye", "dining", "Cedar & Rye"),
            ("2026-12-01T13:00:00+00:00", "credit", 320_000, "Payroll — Lumen Field Analytics", "income", "Lumen Field Analytics"),
            ("2026-12-03T10:22:00+00:00", "debit", 6_400, "Harbor Light Utilities", "utilities", "Harbor Light Utilities"),
            ("2026-12-05T08:05:00+00:00", "debit", 2_215, "Corner Coffee", "dining", "Corner Coffee"),
            ("2026-12-08T12:30:00+00:00", "debit", 15_000, "Transfer to Holiday Savings", "transfer", "SecureBank"),
            ("2026-12-10T08:18:00+00:00", "debit", 4_108, "Northline Transit", "transit", "Northline Transit"),
            ("2026-12-12T15:42:00+00:00", "debit", 21_055, "Oak & Iron Hardware", "shopping", "Oak & Iron Hardware"),
            ("2026-12-15T13:00:00+00:00", "credit", 320_000, "Payroll — Lumen Field Analytics", "income", "Lumen Field Analytics"),
            ("2026-12-16T19:05:00+00:00", "debit", 3_620, "Bluebird Market", "groceries", "Bluebird Market"),
            ("2026-12-17T07:48:00+00:00", "debit", 1_900, "Corner Coffee", "dining", "Corner Coffee"),
        ],
    },
    "jordan-savings": {
        "user": "jordan",
        "type": "savings",
        "nickname": "Holiday Savings",
        "mask": "9033",
        "opening_cents": 1_500_000,
        "transactions": [
            ("2026-10-31T23:59:00+00:00", "credit", 1_875, "Monthly interest", "interest", "SecureBank"),
            ("2026-11-30T23:59:00+00:00", "credit", 1_890, "Monthly interest", "interest", "SecureBank"),
            ("2026-12-08T12:30:00+00:00", "credit", 15_000, "Transfer from Everyday Checking", "transfer", "SecureBank"),
        ],
    },
    "priya-checking": {
        "user": "priya",
        "type": "checking",
        "nickname": "Primary Checking",
        "mask": "2204",
        "opening_cents": 95_000,
        "transactions": [
            ("2026-10-22T13:00:00+00:00", "credit", 280_000, "Payroll — Northwind Studio", "income", "Northwind Studio"),
            ("2026-10-23T18:10:00+00:00", "debit", 6_240, "Bluebird Market", "groceries", "Bluebird Market"),
            ("2026-10-27T09:00:00+00:00", "debit", 14_500, "Harbor Light Utilities", "utilities", "Harbor Light Utilities"),
            ("2026-11-05T13:00:00+00:00", "credit", 280_000, "Payroll — Northwind Studio", "income", "Northwind Studio"),
            ("2026-11-07T12:40:00+00:00", "debit", 9_875, "Cedar & Rye", "dining", "Cedar & Rye"),
            ("2026-11-12T08:20:00+00:00", "debit", 4_500, "Northline Transit", "transit", "Northline Transit"),
            ("2026-11-19T13:00:00+00:00", "credit", 280_000, "Payroll — Northwind Studio", "income", "Northwind Studio"),
            ("2026-11-21T16:15:00+00:00", "debit", 22_000, "ATM withdrawal — Market Square", "cash", "SecureBank ATM"),
            ("2026-12-03T13:00:00+00:00", "credit", 280_000, "Payroll — Northwind Studio", "income", "Northwind Studio"),
            ("2026-12-06T11:11:00+00:00", "debit", 11_330, "Pine Street Pharmacy", "healthcare", "Pine Street Pharmacy"),
            ("2026-12-14T19:45:00+00:00", "debit", 7_980, "West End Books", "shopping", "West End Books"),
            ("2026-12-17T13:00:00+00:00", "credit", 280_000, "Payroll — Northwind Studio", "income", "Northwind Studio"),
        ],
    },
    "priya-savings": {
        "user": "priya",
        "type": "savings",
        "nickname": "Reserve Savings",
        "mask": "7781",
        "opening_cents": 900_000,
        "transactions": [
            ("2026-10-31T23:59:00+00:00", "credit", 1_125, "Monthly interest", "interest", "SecureBank"),
            ("2026-11-16T10:00:00+00:00", "credit", 40_000, "Transfer from Primary Checking", "transfer", "SecureBank"),
            ("2026-11-30T23:59:00+00:00", "credit", 1_187, "Monthly interest", "interest", "SecureBank"),
        ],
    },
}


def user_id(key: str) -> str:
    return stable_id(f"user:{key}")


def account_id(key: str) -> str:
    return stable_id(f"account:{key}")


def transaction_id(account_key: str, index: int) -> str:
    return stable_id(f"txn:{account_key}:{index}")


def ending_balance(account_key: str) -> int:
    ledger = LEDGERS[account_key]
    balance = ledger["opening_cents"]
    for row in ledger["transactions"]:
        amount = row[2]
        balance += amount if row[1] == "credit" else -amount
    return balance


def parse_when(value: str) -> datetime:
    return datetime.fromisoformat(value)
