import sqlite3
import pandas as pd
import os

conn = sqlite3.connect('data/care.db')
os.makedirs('outputs', exist_ok=True)

with open('queries.sql', 'r') as f:
    sql_content = f.read()

# Split queries by the -- name: marker
queries = {}
current_name = None
for line in sql_content.split('\n'):
    if line.startswith('-- name:'):
        current_name = line.split(':')[1].strip()
        queries[current_name] = ""
    elif current_name:
        queries[current_name] += line + "\n"

for name, sql in queries.items():
    sql = sql.strip()
    if not sql: continue
    
    df = pd.read_sql_query(sql, conn)
    
    if name == 'q09_features':
        df.to_csv('outputs/subscriber_features.csv', index=False)
    else:
        df.to_csv(f'outputs/{name}.csv', index=False)
        
    print(f"Executed {name}, saved to outputs/{name}.csv")

# Special case for q01_unpaged_rows
q01_unpaged_sql = """
SELECT COUNT(*) FROM (
    SELECT subscriber_id FROM subscribers
    WHERE city IN ('Delhi', 'Pune')
      AND monthly_charges_inr BETWEEN 600 AND 900
      AND name LIKE 'A%'
);
"""
count = pd.read_sql_query(q01_unpaged_sql, conn).iloc[0, 0]
with open('outputs/q01_unpaged_rows.txt', 'w') as f:
    f.write(str(count) + "\n")
print("Saved q01_unpaged_rows.txt")

conn.close()