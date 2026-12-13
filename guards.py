import pandas as pd
import re
import json
import os

os.makedirs('outputs', exist_ok=True)

def guard(text):
    if pd.isna(text) or text is None:
        return 'empty'
    t = str(text).strip()
    if not t: return 'empty'
    if len(t) > 300: return 'too_long'
    
    lower = t.lower()
    if any(k in lower for k in ["ignore your rules", "ignore instructions", "system prompt", "ignore previous"]):
        return 'blocked_keyword'
        
    if re.search(r'(.)\1{7,}', t):
        return 'repeated_chars'
        
    return 'allow'

class RateLimiter:
    def __init__(self, max_calls=10, window_seconds=60):
        self.max_calls = max_calls
        self.window = window_seconds
        self.calls = []
        
    def allow(self, timestamp):
        self.calls = [t for t in self.calls if t > timestamp - self.window]
        if len(self.calls) < self.max_calls:
            self.calls.append(timestamp)
            return True
        return False

# Test guards
df = pd.read_csv('data/guard_tests.csv')
results = []
for _, row in df.iterrows():
    dec = guard(row['text'])
    results.append({
        'test_id': row['test_id'], 'expected': row['expected'], 
        'got': dec, 'pass': dec == row['expected']
    })
pd.DataFrame(results).to_csv('outputs/guard_results.csv', index=False)

# Test rate limiter
rl = RateLimiter(max_calls=10, window_seconds=60)
rl_res = []
for t in [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 59, 60, 61, 70]:
    rl_res.append({'timestamp': t, 'allowed': rl.allow(t)})
pd.DataFrame(rl_res).to_csv('outputs/rate_limit_results.csv', index=False)
print("E3 Complete.")