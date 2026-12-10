import pandas as pd
import numpy as np
import scipy.stats as stats
import json
import os

os.makedirs('outputs', exist_ok=True)
tickets = pd.read_csv('data/clean/tickets.csv')
closed_tickets = tickets.dropna(subset=['resolution_hours']).copy()

# Task 1
desc = {}
desc['n'] = len(closed_tickets)
desc['mean'] = closed_tickets['resolution_hours'].mean()
desc['median'] = closed_tickets['resolution_hours'].median()
desc['std_sample'] = closed_tickets['resolution_hours'].std(ddof=1)
desc['std_population'] = closed_tickets['resolution_hours'].std(ddof=0)
desc['skew'] = closed_tickets['resolution_hours'].skew()
desc['q1'] = closed_tickets['resolution_hours'].quantile(0.25)
desc['q3'] = closed_tickets['resolution_hours'].quantile(0.75)
pd.DataFrame(list(desc.items()), columns=['metric', 'value']).to_csv('outputs/descriptives.csv', index=False)

outliers = []
iqr = desc['q3'] - desc['q1']
for k in [1.0, 1.5, 3.0]:
    upper = desc['q3'] + k * iqr
    count = (closed_tickets['resolution_hours'] > upper).sum()
    outliers.append({'method': 'IQR', 'parameter': k, 'count': count})

z_scores = (closed_tickets['resolution_hours'] - desc['mean']) / desc['std_population']
outliers.append({'method': 'Z-score', 'parameter': 3, 'count': (np.abs(z_scores) > 3).sum()})
pd.DataFrame(outliers).to_csv('outputs/outliers.csv', index=False)

# Task 2
srs = closed_tickets.sample(400, random_state=7)
strat = closed_tickets.groupby("city", group_keys=False).sample(frac=400/len(closed_tickets), random_state=7)
conv = closed_tickets.sort_values(['city', 'ticket_id']).head(400)

sampling_results = []
for name, sample in [('srs', srs), ('stratified', strat), ('convenience', conv)]:
    err = abs(sample['resolution_hours'].mean() - desc['mean'])
    pop_city_dist = closed_tickets['city'].value_counts(normalize=True)
    sample_city_dist = sample['city'].value_counts(normalize=True)
    tvd_city = 0.5 * sum(abs(pop_city_dist.get(c, 0) - sample_city_dist.get(c, 0)) for c in set(pop_city_dist.index) | set(sample_city_dist.index))
    sampling_results.append({'method': name, 'n': len(sample), 'mean_error': err, 'city_tvd': tvd_city})
pd.DataFrame(sampling_results).to_csv('outputs/sampling.csv', index=False)

rng = np.random.default_rng(42)
values = closed_tickets['resolution_hours'].values
means = [rng.choice(values, size=50, replace=True).mean() for _ in range(500)]
empirical_sd = np.std(means, ddof=1)
theoretical_se = desc['std_population'] / np.sqrt(50)
clt = {
    'empirical_sd_of_means': empirical_sd,
    'theoretical_se': theoretical_se,
    'ratio': empirical_sd / theoretical_se,
    'skew_of_means': stats.skew(means),
    'skew_of_population': desc['skew']
}
with open('outputs/clt.json', 'w') as f:
    json.dump(clt, f, indent=4)

# Task 3
t1_stat, t1_p = stats.ttest_1samp(closed_tickets['resolution_hours'], 24)

closed_tickets['created_at'] = pd.to_datetime(closed_tickets['created_at'])
closed_tickets['dayofweek'] = closed_tickets['created_at'].dt.dayofweek
weekday = closed_tickets[closed_tickets['dayofweek'] < 5]['resolution_hours']
weekend = closed_tickets[closed_tickets['dayofweek'] >= 5]['resolution_hours']
t2_stat, t2_p = stats.ttest_ind(weekday, weekend, equal_var=False)
t2_df = len(weekday) + len(weekend) - 2

agents = pd.read_csv('data/agents.csv')
t3_stat, t3_p = stats.ttest_rel(agents['hours_before'], agents['hours_after'])
t3_df = len(agents) - 1

metros = ['Bengaluru', 'Delhi', 'Hyderabad', 'Mumbai']
metro_tickets = closed_tickets[closed_tickets['city'].isin(metros)]
f_stat, t4_p = stats.f_oneway(*[group['resolution_hours'].values for name, group in metro_tickets.groupby('city')])
t4_df = 3

ct = pd.crosstab(metro_tickets['city'], metro_tickets['channel'])
chi2, t5_p, t5_df, _ = stats.chi2_contingency(ct)

hyp = [
    {'test_id': 'T1', 'description': 'One-sample t-test (H0: mean = 24)', 'statistic': t1_stat, 'df': len(closed_tickets)-1, 'p_value': t1_p, 'decision': 'reject_H0' if t1_p < 0.05 else 'fail_to_reject_H0'},
    {'test_id': 'T2', 'description': 'Two-sample t-test (weekday vs weekend)', 'statistic': t2_stat, 'df': t2_df, 'p_value': t2_p, 'decision': 'reject_H0' if t2_p < 0.05 else 'fail_to_reject_H0'},
    {'test_id': 'T3', 'description': 'Paired t-test (agents)', 'statistic': t3_stat, 'df': t3_df, 'p_value': t3_p, 'decision': 'reject_H0' if t3_p < 0.05 else 'fail_to_reject_H0'},
    {'test_id': 'T4', 'description': 'One-way ANOVA (4 cities)', 'statistic': f_stat, 'df': t4_df, 'p_value': t4_p, 'decision': 'reject_H0' if t4_p < 0.05 else 'fail_to_reject_H0'},
    {'test_id': 'T5', 'description': 'Chi-square (city vs channel)', 'statistic': chi2, 'df': t5_df, 'p_value': t5_p, 'decision': 'reject_H0' if t5_p < 0.05 else 'fail_to_reject_H0'}
]
pd.DataFrame(hyp).to_csv('outputs/hypothesis_tests.csv', index=False)

# Task 4
ci = []
for city in metros:
    vals = metro_tickets[metro_tickets['city'] == city]['resolution_hours']
    n = len(vals)
    m = vals.mean()
    s = vals.std(ddof=1)
    t_crit = stats.t.ppf(0.975, n-1)
    margin = t_crit * s / np.sqrt(n)
    ci.append({'city': city, 'n': n, 'mean': m, 'ci_low': m - margin, 'ci_high': m + margin})
pd.DataFrame(ci).to_csv('outputs/confidence_intervals.csv', index=False)

error_rates = []
true_means = [24, 28]
sample_sizes = [40, 160]
rng_err = np.random.default_rng(11)
base_values = closed_tickets['resolution_hours'].values
for tm in true_means:
    shifted_values = base_values - base_values.mean() + tm
    for ss in sample_sizes:
        rejections = 0
        for _ in range(2000):
            sample = rng_err.choice(shifted_values, size=ss, replace=True)
            _, p = stats.ttest_1samp(sample, 24)
            if p < 0.05:
                rejections += 1
        error_rates.append({'true_mean': tm, 'sample_size': ss, 'rejection_rate': rejections / 2000})
pd.DataFrame(error_rates).to_csv('outputs/error_rates.csv', index=False)

print("Part C Stats complete!")