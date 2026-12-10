import pandas as pd
import numpy as np
import json
import os
import time
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_validate, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.metrics import roc_auc_score, accuracy_score, precision_score, recall_score, f1_score
from imblearn.over_sampling import SMOTE

os.makedirs('outputs', exist_ok=True)
SEED = 42

# 1. Load data
print("Loading data...")
df = pd.read_csv('outputs/subscriber_features.csv')

candidates = [
    'tenure_months', 'monthly_charges_inr', 'support_calls_30d', 'autopay',
    'tickets_90d', 'avg_resolution_hours', 'high_priority_tickets',
    'usage_change_pct', 'usage_3m_avg_gb', 'line', 'contract'
]

# Fill empty counts with 0
df['tickets_90d'] = df['tickets_90d'].fillna(0)
df['high_priority_tickets'] = df['high_priority_tickets'].fillna(0)

# Encoding
X_encoded = pd.get_dummies(df[candidates], columns=["line", "contract"], drop_first=True).astype(float)
y = df['churned']

# Split
X_train, X_test, y_train, y_test = train_test_split(
    X_encoded, y, test_size=0.2, random_state=SEED, stratify=y
)

# Task 1: Split and baseline
print("Task 1: Split and baseline...")
split_baseline = {
    'train_rows': len(X_train),
    'test_rows': len(X_test),
    'train_churners': int(y_train.sum()),
    'test_churners': int(y_test.sum()),
    'lazy_accuracy': float((y_test == 0).mean()),
    'lazy_recall': 0.0
}

# Task 2: Hunt for leakage
print("Task 2: Hunt for leakage...")
leakage_scan_data = []
for feat in candidates[:-2]: # 9 numeric
    df_feat = df[feat].copy()
    if feat == 'avg_resolution_hours':
        df_feat = df_feat.fillna(df_feat.median())
    auc = roc_auc_score(y, df_feat)
    auc = max(auc, 1 - auc)
    leakage_scan_data.append({'feature': feat, 'single_feature_auc': auc, 'flagged': auc >= 0.90})

auc_ret = roc_auc_score(y, df['retention_offer_declined'])
auc_ret = max(auc_ret, 1 - auc_ret)
leakage_scan_data.append({'feature': 'retention_offer_declined', 'single_feature_auc': auc_ret, 'flagged': auc_ret >= 0.90})

canc_ind = df['cancellation_reason'].notna().astype(int)
auc_canc = roc_auc_score(y, canc_ind)
auc_canc = max(auc_canc, 1 - auc_canc)
leakage_scan_data.append({'feature': 'cancellation_reason', 'single_feature_auc': auc_canc, 'flagged': auc_canc >= 0.90})

pd.DataFrame(leakage_scan_data).to_csv('outputs/leakage_scan.csv', index=False)

# Leakage model comparison
X_leaks = X_encoded.copy()
X_leaks['retention_offer_declined'] = df['retention_offer_declined']
X_leaks['cancellation_reason'] = canc_ind
X_train_leaks, X_test_leaks, _, _ = train_test_split(X_leaks, y, test_size=0.2, random_state=SEED, stratify=y)

pipe_clean = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=1000, random_state=SEED))
pipe_clean.fit(X_train, y_train)
test_auc_clean = roc_auc_score(y_test, pipe_clean.predict_proba(X_test)[:, 1])
coefs_clean = pipe_clean.named_steps['logisticregression'].coef_[0]
max_coef_clean = np.max(np.abs(coefs_clean))
med_other_clean = np.median(np.abs(np.sort(np.abs(coefs_clean))[:-1]))

pipe_leaks = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=1000, random_state=SEED))
pipe_leaks.fit(X_train_leaks, y_train)
test_auc_leaks = roc_auc_score(y_test, pipe_leaks.predict_proba(X_test_leaks)[:, 1])
coefs_leaks = pipe_leaks.named_steps['logisticregression'].coef_[0]
max_coef_leaks = np.max(np.abs(coefs_leaks))
med_other_leaks = np.median(np.abs(np.sort(np.abs(coefs_leaks))[:-1]))

pd.DataFrame([
    {'variant': 'clean', 'test_auc': test_auc_clean, 'largest_abs_coefficient': max_coef_clean, 'median_abs_other_coefficients': med_other_clean},
    {'variant': 'with_leaks', 'test_auc': test_auc_leaks, 'largest_abs_coefficient': max_coef_leaks, 'median_abs_other_coefficients': med_other_leaks}
]).to_csv('outputs/leakage_model_comparison.csv', index=False)


# Task 3: Compare model families
print("Task 3: Compare model families...")
models = {
    'lr': LogisticRegression(max_iter=1000, random_state=SEED),
    'knn_k3': KNeighborsClassifier(n_neighbors=3),
    'knn_k5': KNeighborsClassifier(n_neighbors=5),
    'knn_k7': KNeighborsClassifier(n_neighbors=7),
    'knn_k9': KNeighborsClassifier(n_neighbors=9),
    'knn_k11': KNeighborsClassifier(n_neighbors=11),
    'knn_k7_manhattan': KNeighborsClassifier(n_neighbors=7, p=1),
    'dt_entropy': DecisionTreeClassifier(criterion="entropy", random_state=SEED),
    'dt_gini': DecisionTreeClassifier(criterion="gini", random_state=SEED),
    'dt_entropy_d4': DecisionTreeClassifier(criterion="entropy", max_depth=4, random_state=SEED),
    'rf_10': RandomForestClassifier(n_estimators=10, random_state=SEED),
    'rf_20': RandomForestClassifier(n_estimators=20, random_state=SEED),
    'rf_50': RandomForestClassifier(n_estimators=50, random_state=SEED),
    'rf_100': RandomForestClassifier(n_estimators=100, random_state=SEED),
    'gb_lr0.1': GradientBoostingClassifier(learning_rate=0.1, max_depth=3, n_estimators=100, random_state=SEED),
    'gb_lr0.5': GradientBoostingClassifier(learning_rate=0.5, max_depth=3, n_estimators=100, random_state=SEED)
}

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
scoring = {'f1': 'f1', 'roc_auc': 'roc_auc', 'accuracy': 'accuracy'}
model_comp_results = []

for name, model in models.items():
    pipe = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), model)
    cv_res = cross_validate(pipe, X_train, y_train, cv=cv, scoring=scoring, return_train_score=True, n_jobs=-1)
    
    cv_auc_mean = cv_res['test_roc_auc'].mean()
    cv_auc_std = cv_res['test_roc_auc'].std(ddof=1)
    
    model_comp_results.append({
        'model': name, 'cv_f1_mean': cv_res['test_f1'].mean(), 'cv_f1_std': cv_res['test_f1'].std(ddof=1),
        'cv_auc_mean': cv_auc_mean, 'cv_auc_std': cv_auc_std, 'cv_auc_low': cv_auc_mean - 2 * cv_auc_std,
        'cv_auc_high': cv_auc_mean + 2 * cv_auc_std, 'cv_accuracy_mean': cv_res['test_accuracy'].mean(),
        'train_accuracy_mean': cv_res['train_accuracy'].mean(), 'fit_seconds_mean': cv_res['fit_time'].mean()
    })

pd.DataFrame(model_comp_results).to_csv('outputs/model_comparison.csv', index=False)


# Task 4: Handle the imbalance
print("Task 4: Handle the imbalance...")
pipe_none = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=1000, random_state=SEED))
pipe_none.fit(X_train, y_train)
preds_none = pipe_none.predict(X_test)
probs_none = pipe_none.predict_proba(X_test)[:, 1]

pipe_bal = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=1000, random_state=SEED))
pipe_bal.fit(X_train, y_train)
preds_bal = pipe_bal.predict(X_test)
probs_bal = pipe_bal.predict_proba(X_test)[:, 1]

imputer = SimpleImputer(strategy="median")
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(imputer.fit_transform(X_train))
X_test_scaled = scaler.transform(imputer.transform(X_test))

smote = SMOTE(random_state=SEED)
X_train_smote, y_train_smote = smote.fit_resample(X_train_scaled, y_train)

split_baseline['smote_train_rows'] = len(X_train_smote)
split_baseline['smote_train_churners'] = int(y_train_smote.sum())

lr_smote = LogisticRegression(max_iter=1000, random_state=SEED)
lr_smote.fit(X_train_smote, y_train_smote)
preds_smote = lr_smote.predict(X_test_scaled)
probs_smote = lr_smote.predict_proba(X_test_scaled)[:, 1]

imbalance_results = []
for strat, preds, probs in [('none', preds_none, probs_none), ('class_weight_balanced', preds_bal, probs_bal), ('smote', preds_smote, probs_smote)]:
    imbalance_results.append({
        'strategy': strat, 'accuracy': accuracy_score(y_test, preds), 'precision': precision_score(y_test, preds),
        'recall': recall_score(y_test, preds), 'f1': f1_score(y_test, preds), 'roc_auc': roc_auc_score(y_test, probs)
    })
pd.DataFrame(imbalance_results).to_csv('outputs/imbalance_comparison.csv', index=False)


# Task 5: Choose threshold by money
print("Task 5: Choose threshold by money...")
probs = probs_none
thresholds = np.arange(0.10, 0.75, 0.05)
thresh_results = []

for t in thresholds:
    t_round = round(t, 2)
    preds_t = (probs >= t_round).astype(int)
    tp = int(((y_test == 1) & (preds_t == 1)).sum())
    fp = int(((y_test == 0) & (preds_t == 1)).sum())
    fn = int(((y_test == 1) & (preds_t == 0)).sum())
    
    net_val = tp * 0.35 * 4800 - (tp + fp) * 500
    
    thresh_results.append({
        'threshold': t_round, 'tp': tp, 'fp': fp, 'fn': fn,
        'precision': precision_score(y_test, preds_t, zero_division=0), 'recall': recall_score(y_test, preds_t, zero_division=0),
        'f1': f1_score(y_test, preds_t, zero_division=0), 'net_value_inr': net_val
    })

thresh_df = pd.DataFrame(thresh_results)
thresh_df.to_csv('outputs/threshold_table.csv', index=False)

best_net_row = thresh_df.loc[thresh_df['net_value_inr'].idxmax()]
best_f1_row = thresh_df.sort_values(['f1', 'threshold'], ascending=[False, True]).iloc[0]

chosen_threshold_json = {
    'threshold': float(best_net_row['threshold']), 'net_value_inr': float(best_net_row['net_value_inr']),
    'f1_optimal_threshold': float(best_f1_row['threshold']), 'net_value_at_f1_optimal_inr': float(best_f1_row['net_value_inr'])
}
with open('outputs/chosen_threshold.json', 'w') as f:
    json.dump(chosen_threshold_json, f, indent=4)
    
with open('outputs/split_and_baseline.json', 'w') as f:
    json.dump(split_baseline, f, indent=4)


# Task 6: Read the model and score everyone
print("Task 6: Read the model and score everyone...")
pipe_final = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=1000, random_state=SEED))
pipe_final.fit(X_train, y_train)
coefs = pipe_final.named_steps['logisticregression'].coef_[0]
pd.DataFrame({'feature': X_train.columns, 'coefficient': coefs}).to_csv('outputs/lr_coefficients.csv', index=False)

pipe_oof = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=1000, random_state=SEED))
oof_probs = cross_val_predict(pipe_oof, X_encoded, y, cv=cv, method="predict_proba")[:, 1]

threshold = chosen_threshold_json['threshold']
risk_bands = []
for p in oof_probs:
    if p >= threshold: risk_bands.append('High')
    elif p >= threshold / 2: risk_bands.append('Medium')
    else: risk_bands.append('Low')

churn_scores = pd.DataFrame({
    'subscriber_id': df['subscriber_id'],
    'churn_probability': np.round(oof_probs, 4),
    'risk_band': risk_bands
})
churn_scores.to_csv('outputs/churn_scores.csv', index=False)

oof_auc = roc_auc_score(y, oof_probs)
band_counts = churn_scores['risk_band'].value_counts()
actual_churn_rates = df.assign(risk_band=risk_bands).groupby('risk_band')['churned'].mean()

summary_json = {
    'oof_roc_auc': float(oof_auc), 'threshold': float(threshold),
    'rows_per_band': {'High': int(band_counts.get('High', 0)), 'Medium': int(band_counts.get('Medium', 0)), 'Low': int(band_counts.get('Low', 0))},
    'churn_rate_per_band': {'High': float(actual_churn_rates.get('High', 0)), 'Medium': float(actual_churn_rates.get('Medium', 0)), 'Low': float(actual_churn_rates.get('Low', 0))}
}
with open('outputs/churn_scores_summary.json', 'w') as f:
    json.dump(summary_json, f, indent=4)

print("Part D complete!")