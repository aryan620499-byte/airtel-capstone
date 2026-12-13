import pandas as pd
import json
import os

os.makedirs('outputs', exist_ok=True)

extractions = pd.read_csv('outputs/extraction_results.csv')
extractions = extractions[extractions['status'] == 'accepted']

tickets = pd.read_csv('data/clean/tickets.csv')[['ticket_id', 'subscriber_id', 'created_at']]
churn = pd.read_csv('outputs/churn_scores.csv')[['subscriber_id', 'risk_band', 'churn_probability']]

# Merge
df = extractions.merge(tickets, on='ticket_id').merge(churn, on='subscriber_id')

# Map urgency for sorting
df['u_rank'] = df['urgency'].map({'urgent': 0, 'normal': 1, 'low': 2})
df['r_rank'] = df['risk_band'].map({'High': 0, 'Medium': 1, 'Low': 2})

# Queue 1: Urgency only
q_urg = df.sort_values(by=['u_rank', 'created_at', 'ticket_id']).head(25)

# Queue 2: Risk aware
q_risk = df.sort_values(by=['u_rank', 'r_rank', 'created_at', 'ticket_id']).head(25)

q_risk.to_csv('outputs/priority_queue.csv', index=False)

# Evaluation
base_churn = pd.read_csv('outputs/subscriber_features.csv')['churned'].mean()

urg_subs = q_urg['subscriber_id'].unique()
urg_churn = df[df['subscriber_id'].isin(urg_subs)]['churn_probability'].mean()

risk_subs = q_risk['subscriber_id'].unique()
risk_churn = df[df['subscriber_id'].isin(risk_subs)]['churn_probability'].mean()

lift = risk_churn / base_churn
low_band = q_urg[q_urg['risk_band'] == 'Low'].shape[0]

with open('outputs/queue_evaluation.json', 'w') as f:
    json.dump({
        'base_churn_rate': float(base_churn),
        'urgency_only_distinct_subscribers': len(urg_subs),
        'urgency_only_churn_rate': float(urg_churn),
        'risk_aware_distinct_subscribers': len(risk_subs),
        'risk_aware_churn_rate': float(risk_churn),
        'risk_aware_lift': float(lift),
        'urgency_only_low_band_tickets': int(low_band)
    }, f, indent=4)
    
print("E5 Complete.")