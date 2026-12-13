import pandas as pd
import json
import os
from contract import clean_for_prompt, build_prompt, parse, check
from mock_llm import mock_extract

os.makedirs('outputs', exist_ok=True)

def extract(ticket_id, text, max_attempts):
    feedback = ""
    for attempt in range(1, max_attempts + 1):
        prompt = build_prompt(text, feedback)
        try:
            raw = mock_extract(prompt, ticket_id, attempt)
            result = parse(raw)
            problems = check(result)
            if not problems:
                return result, attempt, None
            feedback = "; ".join(problems)
        except ValueError as e:
            feedback = str(e)
    return None, max_attempts, feedback

def run_eval(max_attempts):
    tickets = pd.read_csv('data/clean/tickets.csv').head(300)
    accepted, rejected, total_attempts, total_chars = 0, 0, 0, 0
    results = []
    
    for _, row in tickets.iterrows():
        text = clean_for_prompt(row['text']) if 'text' in row else clean_for_prompt(row['description'])
        # Fallback if column name differs
        if 'text' not in row and 'description' not in row:
            text = clean_for_prompt(row.get('ticket_text', ''))
            
        prompt = build_prompt(text)
        total_chars += len(prompt)
        
        res, att, fail = extract(row['ticket_id'], text, max_attempts)
        total_attempts += att
        
        if res:
            accepted += 1
            results.append({
                'ticket_id': row['ticket_id'], 'status': 'accepted', 'attempts': att,
                'failure_reason': '', 'issue_type': res.get('issue_type', ''),
                'urgency': res.get('urgency', '')
            })
        else:
            rejected += 1
            results.append({
                'ticket_id': row['ticket_id'], 'status': 'rejected', 'attempts': att,
                'failure_reason': fail, 'issue_type': '', 'urgency': ''
            })
            
    return accepted, rejected, total_attempts / 300.0, total_chars, results

# Task 3: Measure
tradeoff_data = []
for ma in [1, 2, 3]:
    acc, rej, mean_att, chars, _ = run_eval(ma)
    tradeoff_data.append({'max_attempts': ma, 'accepted': acc, 'rejected': rej, 'mean_attempts': mean_att, 'prompt_chars': chars})
    
pd.DataFrame(tradeoff_data).to_csv('outputs/extraction_tradeoff.csv', index=False)

# Run for max_attempts=2 to get detailed results
_, _, _, _, results_2 = run_eval(2)
pd.DataFrame(results_2).to_csv('outputs/extraction_results.csv', index=False)

# Prompt cleaning stats
tickets = pd.read_csv('data/clean/tickets.csv').head(300)
raw_texts = [row.get('text', row.get('description', row.get('ticket_text', ''))) for _, row in tickets.iterrows()]
before = sum(len(str(t)) for t in raw_texts)
after = sum(len(clean_for_prompt(str(t))) for t in raw_texts)
reduction = (before - after) / before * 100

with open('outputs/prompt_cleaning.json', 'w') as f:
    json.dump({'chars_before': before, 'chars_after': after, 'reduction_pct': reduction}, f, indent=4)

# Quality
accepted_df = pd.DataFrame(results_2)
accepted_df = accepted_df[accepted_df['status'] == 'accepted']
# We assume ticket categories are in the raw data, we map them
mapping = {'billing': 'billing', 'router': 'technical', 'roaming': 'technical', 'sim': 'technical', 'cancellation': 'cancellation', 'other': 'other'}
matches = 0
for _, row in accepted_df.iterrows():
    orig = tickets[tickets['ticket_id'] == row['ticket_id']].iloc[0]
    orig_cat = orig.get('category', 'other')
    expected = mapping.get(orig_cat, 'other')
    if row['issue_type'] == expected:
        matches += 1
        
agreement = matches / len(accepted_df) if len(accepted_df) > 0 else 0
with open('outputs/extraction_quality.json', 'w') as f:
    json.dump({'accepted': len(accepted_df), 'issue_type_agreement': agreement}, f, indent=4)

print("E1 Complete.")