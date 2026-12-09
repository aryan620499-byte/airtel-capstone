import sqlite3
import pandas as pd
import os

DB_PATH = 'data/care.db'
os.makedirs('outputs', exist_ok=True)

if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON;")
cursor = conn.cursor()

with open('schema.sql', 'r') as f:
    schema_sql = f.read()
cursor.executescript(schema_sql)

print("Loading clean data...")
subs = pd.read_csv('data/clean/subscribers.csv')
imputed_cols = [c for c in subs.columns if '_imputed' in c]
subs = subs.drop(columns=imputed_cols)
subs['autopay'] = subs['autopay'].map({'Yes': 1, 'No': 0})

plans = pd.read_csv('data/plans.csv')
agents = pd.read_csv('data/agents.csv')
tickets = pd.read_csv('data/clean/tickets.csv')
usage = pd.read_csv('data/clean/monthly_usage.csv')
usage = usage.rename(columns={'data_gb': 'data_used_gb'})

# --- THE FIX: FILTER COLUMNS TO MATCH SCHEMA ---
# This prevents the "no column named X" error by only keeping the exact columns we defined.
plans = plans[['plan_id', 'plan_name', 'line', 'monthly_price_inr', 'data_cap_gb']]
agents = agents[['agent_id', 'agent_name']]
tickets = tickets[['ticket_id', 'subscriber_id', 'agent_id', 'category', 'priority', 'created_at', 'resolution_hours']]
usage = usage[['subscriber_id', 'month', 'data_used_gb']]
# -----------------------------------------------

print("Loading plans...")
plans.to_sql('plans', conn, if_exists='append', index=False)

print("Loading agents...")
agents.to_sql('agents', conn, if_exists='append', index=False)

print("Loading subscribers...")
subs.to_sql('subscribers', conn, if_exists='append', index=False)

print("Loading tickets...")
tickets.to_sql('tickets', conn, if_exists='append', index=False)

print("Loading monthly_usage...")
usage.to_sql('monthly_usage', conn, if_exists='append', index=False)

# Save db counts
tables = ['plans', 'subscribers', 'agents', 'tickets', 'monthly_usage']
counts = []
for t in tables:
    count = cursor.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    counts.append({'table': t, 'rows': count})
pd.DataFrame(counts).to_csv('outputs/db_counts.csv', index=False)

# 2. Constraint Tests
print("Running constraint tests...")
tests = [
    ("fk_unknown_plan", "INSERT INTO subscribers (subscriber_id, name, phone, city, plan_id, contract, tenure_months, monthly_charges_inr, autopay, retention_offer_declined, churned, billing_mismatch, signup_date_invalid) VALUES ('TEST01', 'Test', '1234567890', 'Delhi', 'P99', 'one-year', 12, 100.0, 1, 0, 0, 0, 0)"),
    ("pk_duplicate", "INSERT INTO subscribers (subscriber_id, name, phone, city, plan_id, contract, tenure_months, monthly_charges_inr, autopay, retention_offer_declined, churned, billing_mismatch, signup_date_invalid) VALUES ('S00001', 'Test', '1234567890', 'Delhi', 'P01', 'one-year', 12, 100.0, 1, 0, 0, 0, 0)"),
    ("unique_phone", "INSERT INTO subscribers (subscriber_id, name, phone, city, plan_id, contract, tenure_months, monthly_charges_inr, autopay, retention_offer_declined, churned, billing_mismatch, signup_date_invalid) VALUES ('TEST02', 'Test', (SELECT phone FROM subscribers LIMIT 1), 'Delhi', 'P01', 'one-year', 12, 100.0, 1, 0, 0, 0, 0)"),
    ("not_null_name", "INSERT INTO subscribers (subscriber_id, name, phone, city, plan_id, contract, tenure_months, monthly_charges_inr, autopay, retention_offer_declined, churned, billing_mismatch, signup_date_invalid) VALUES ('TEST03', NULL, '1234567890', 'Delhi', 'P01', 'one-year', 12, 100.0, 1, 0, 0, 0, 0)"),
    ("fk_unknown_subscriber", "INSERT INTO tickets (ticket_id, subscriber_id, agent_id, category, priority, created_at) VALUES ('T9999', 'S9999', 'A01', 'billing', 'Low', '2026-08-01')")
]

test_results = []
for name, sql in tests:
    try:
        cursor.execute(sql)
        test_results.append({"test": name, "raised": False, "message": "No error raised"})
    except sqlite3.IntegrityError as e:
        test_results.append({"test": name, "raised": True, "message": str(e)})
    finally:
        conn.rollback()

try:
    cursor.execute("INSERT INTO subscribers (subscriber_id, name, phone, city, plan_id, contract, tenure_months, monthly_charges_inr, autopay, retention_offer_declined, churned, billing_mismatch, signup_date_invalid) VALUES ('TEST04', 'Test', '1234567890', 'Delhi', 'P01', 'one-year', 12, 100.0, 1, 0, 0, 0, 0)")
    row = cursor.execute("SELECT country, support_calls_30d FROM subscribers WHERE subscriber_id = 'TEST04'").fetchone()
    test_results.append({"test": "defaults", "raised": False, "message": f"country={row[0]};support_calls_30d={row[1]}"})
    conn.rollback()
except Exception as e:
    test_results.append({"test": "defaults", "raised": True, "message": str(e)})
    conn.rollback()

pd.DataFrame(test_results).to_csv('outputs/constraint_tests.csv', index=False)
conn.commit()
conn.close()
print("Database built and constraint tests complete.")