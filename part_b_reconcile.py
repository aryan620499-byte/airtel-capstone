# Note on q08 S1861: SQL rounds half away from zero while pandas rounds it to the even digit, 
# so the two engines can differ by 0.01 on an exact half.
import sqlite3
import pandas as pd
import numpy as np
import duckdb
import time
import os

conn = sqlite3.connect('data/care.db')
os.makedirs('outputs', exist_ok=True)

subs = pd.read_csv('data/clean/subscribers.csv')
subs['autopay'] = subs['autopay'].map({'Yes': 1, 'No': 0})
plans = pd.read_csv('data/plans.csv')
tickets = pd.read_csv('data/clean/tickets.csv')
usage = pd.read_csv('data/clean/monthly_usage.csv')
usage = usage.rename(columns={'data_gb': 'data_used_gb'})

for df in [subs, plans, tickets, usage]:
    df.columns = [c.strip() for c in df.columns]

reconciliation = []
timings = []

def compare(name, df_pd, sql_file, engine_name="pandas"):
    df_sql = pd.read_csv(f'outputs/{sql_file}.csv')
    
    sort_cols = list(df_pd.columns)
    df_pd_c = df_pd.sort_values(by=sort_cols).reset_index(drop=True)
    df_sql_c = df_sql.sort_values(by=sort_cols).reset_index(drop=True)
    
    match = len(df_pd_c) == len(df_sql_c)
    
    if match:
        for col in df_pd_c.columns:
            pd_vals = pd.to_numeric(df_pd_c[col], errors='coerce').replace([np.inf, -np.inf], np.nan).fillna(0).round(2)
            sql_vals = pd.to_numeric(df_sql_c[col], errors='coerce').replace([np.inf, -np.inf], np.nan).fillna(0).round(2)
            
            if not np.allclose(pd_vals.values, sql_vals.values, atol=0.01 + 1e-9):
                match = False
                print(f"\n--- [{name}] Numeric mismatch in '{col}' ---")
                break

    reconciliation.append({
        "query": name, "engine": engine_name, "rows": len(df_pd_c), 
        "sql_rows": len(df_sql_c), "other": engine_name, "match": match
    })

print("Reconciling with Pandas...")

# q02
t0 = time.time()
p_subs = plans.merge(subs, on='plan_id', how='inner')
q02_pd = p_subs.groupby('plan_id').agg(
    subscribers=('subscriber_id', 'count'),
    avg_charges_inr=('monthly_charges_inr', 'mean'),
    churn_rate_pct=('churned', lambda x: x.sum() * 100.0 / len(x))
).reset_index()
compare('q02', q02_pd, 'q02_plan_summary')
timings.append({"engine": "pandas", "query": "q02", "seconds": time.time() - t0})

# q03
t0 = time.time()
q03_pd = plans.merge(subs, on='plan_id', how='left').groupby(['plan_id', 'plan_name']).agg(
    subscribers=('subscriber_id', 'count')
).reset_index()
compare('q03', q03_pd, 'q03_plan_leftjoin')
timings.append({"engine": "pandas", "query": "q03", "seconds": time.time() - t0})

# q05
t0 = time.time()
tickets['category'] = tickets['category'].astype(str).str.strip().str.lower()
b_set = set(tickets[tickets['category'] == 'billing']['subscriber_id'])
r_set = set(tickets[tickets['category'] == 'router']['subscriber_id'])
q05_pd = pd.DataFrame([{
    'n_union_all': len(b_set) + len(r_set),
    'n_union': len(b_set | r_set),
    'n_intersect': len(b_set & r_set),
    'n_billing_only': len(b_set - r_set)
}])
compare('q05', q05_pd, 'q05_set_operations')
timings.append({"engine": "pandas", "query": "q05", "seconds": time.time() - t0})

# q07
t0 = time.time()
subs_sorted = subs.sort_values(['city', 'monthly_charges_inr', 'subscriber_id'], ascending=[True, False, True])
subs_sorted['row_num'] = subs_sorted.groupby('city').cumcount() + 1
subs_sorted['rnk'] = subs_sorted.groupby('city')['monthly_charges_inr'].rank(method='min', ascending=False)
subs_sorted['dense_rnk'] = subs_sorted.groupby('city')['monthly_charges_inr'].rank(method='dense', ascending=False)
city_avgs = subs.groupby('city')['monthly_charges_inr'].mean().reset_index(name='city_avg_charges_inr')
q07_pd = subs_sorted[subs_sorted['row_num'] <= 3].merge(city_avgs, on='city')
q07_pd = q07_pd[['city', 'subscriber_id', 'monthly_charges_inr', 'row_num', 'rnk', 'dense_rnk', 'city_avg_charges_inr']]
compare('q07', q07_pd, 'q07_top_per_city')
timings.append({"engine": "pandas", "query": "q07", "seconds": time.time() - t0})

# q08
t0 = time.time()
usage_sorted = usage.sort_values(['subscriber_id', 'month'])
pivot = usage_sorted.pivot(index='subscriber_id', columns='month', values='data_used_gb')
q08_pd = pd.DataFrame(index=pivot.index)
q08_pd['usage_oct_gb'] = pivot.get('2026-10')
q08_pd['usage_sep_gb'] = pivot.get('2026-09')
q08_pd['usage_change_pct'] = ((q08_pd['usage_oct_gb'] - q08_pd['usage_sep_gb']) / q08_pd['usage_sep_gb'] * 100).replace([np.inf, -np.inf], np.nan).round(2)
usage_sorted['usage_3m_avg_gb'] = usage_sorted.groupby('subscriber_id')['data_used_gb'].transform(lambda x: x.rolling(3, min_periods=1).mean()).round(2)
oct_roll = usage_sorted[usage_sorted['month'] == '2026-10'].set_index('subscriber_id')['usage_3m_avg_gb']
q08_pd['usage_3m_avg_gb'] = oct_roll
q08_pd = q08_pd.reset_index()
compare('q08', q08_pd, 'q08_usage_trend')
timings.append({"engine": "pandas", "query": "q08", "seconds": time.time() - t0})

# q01 unpaged rows
q01_unpaged = subs[(subs['city'].isin(['Delhi', 'Pune'])) & 
                   (subs['monthly_charges_inr'].between(600, 900)) & 
                   (subs['name'].str.startswith('A'))].shape[0]
with open('outputs/q01_unpaged_rows.txt', 'w') as f:
    f.write(str(q01_unpaged) + "\n")

print("Reconciling with DuckDB...")
with open('queries.sql', 'r') as f:
    sql_content = f.read()
q07_sql = sql_content.split("-- name: q07_top_per_city\n")[1].split("-- name:")[0].strip()
q08_sql = sql_content.split("-- name: q08_usage_trend\n")[1].split("-- name:")[0].strip()

# Initialize DuckDB connection ONCE here
duck_conn = duckdb.connect()
duck_conn.register('subscribers', subs)
duck_conn.register('plans', plans)
duck_conn.register('tickets', tickets)
duck_conn.register('monthly_usage', usage)

# Time & Compare q07
t0 = time.time()
q07_duck = duck_conn.execute(q07_sql).df()
compare('q07', q07_duck, 'q07_top_per_city', engine_name='duckdb')
timings.append({"engine": "duckdb", "query": "q07", "seconds": time.time() - t0})

# Time & Compare q08
t0 = time.time()
q08_duck = duck_conn.execute(q08_sql).df()
compare('q08', q08_duck, 'q08_usage_trend', engine_name='duckdb')
timings.append({"engine": "duckdb", "query": "q08", "seconds": time.time() - t0})

pd.DataFrame(reconciliation).to_csv('outputs/sql_pandas_reconciliation.csv', index=False)
# --- SQLite Timings ---
print("Timing SQLite...")
# q07 SQLite
t0 = time.time()
pd.read_sql_query(q07_sql, conn)
timings.append({"engine": "sqlite", "query": "q07", "seconds": time.time() - t0})

# q08 SQLite
t0 = time.time()
pd.read_sql_query(q08_sql, conn)
timings.append({"engine": "sqlite", "query": "q08", "seconds": time.time() - t0})

pd.DataFrame(timings).to_csv('outputs/engine_comparison.csv', index=False)


print("Reconciliation complete!")