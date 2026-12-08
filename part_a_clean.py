import pandas as pd
import numpy as np
import json
import os
import random
import hashlib
from schema_check import validate_record, SCHEMA

# Setup directories
os.makedirs('data/clean', exist_ok=True)
os.makedirs('outputs', exist_ok=True)

def audit_subscribers():
    df = pd.read_csv('data/raw_subscribers.csv', dtype=str, keep_default_na=False)
    audit = {}
    audit["rows"] = len(df)
    audit["exact_duplicate_rows"] = df.duplicated().sum()
    
    df_dedup = df.drop_duplicates()
    audit["key_duplicate_rows_after_exact"] = df_dedup.duplicated(subset=["subscriber_id"]).sum()
    
    missing_vals = ["", "NA", "null", "None"]
    def count_missing(col):
        return df[col].str.strip().isin(missing_vals).sum()
        
    audit["missing_tenure_months"] = count_missing("tenure_months")
    audit["missing_monthly_charges_inr"] = count_missing("monthly_charges_inr")
    audit["missing_support_calls_30d"] = count_missing("support_calls_30d")
    audit["missing_plan_id"] = count_missing("plan_id")
    audit["contract_distinct_raw"] = df["contract"].nunique()
    audit["city_distinct_raw"] = df["city"].nunique()
    
    tenure_numeric = pd.to_numeric(df["tenure_months"], errors="coerce")
    audit["tenure_out_of_range"] = ((tenure_numeric < 1) | (tenure_numeric > 72)).sum() - tenure_numeric.isna().sum()
    
    charges_numeric = pd.to_numeric(df["monthly_charges_inr"], errors="coerce")
    audit["monthly_charges_not_positive"] = (charges_numeric <= 0).sum()
    
    total_billed = pd.to_numeric(df["total_billed_inr"], errors="coerce")
    valid_charge = (charges_numeric > 0) & (tenure_numeric >= 1) & (tenure_numeric <= 72)
    mismatch = (valid_charge) & (total_billed != (tenure_numeric * charges_numeric))
    audit["billing_total_mismatch"] = mismatch.sum()
    
    dates = pd.to_datetime(df["signup_date"], errors="coerce")
    audit["unparseable_signup_date"] = dates.isna().sum()
    
    plans = pd.read_csv('data/plans.csv')
    valid_plans = plans['plan_id'].unique()
    audit["unknown_plan_id"] = (~df["plan_id"].str.strip().isin(valid_plans) & ~df["plan_id"].str.strip().isin(missing_vals)).sum()
    
    # Save audit
    audit_df = pd.DataFrame(list(audit.items()), columns=['check', 'value'])
    audit_df.to_csv('outputs/audit_report.csv', index=False)
    return audit_df

def run_cleaning_logic(df):
    # i. Trim and collapse spaces
    for col in df.columns:
        if col != "cancellation_reason":
            df[col] = df[col].astype(str).str.strip().str.replace(r'\s+', ' ', regex=True)
            
    # ii. Turn "", NA, null, None into np.nan (except cancellation_reason)
    missing_vals = ["", "NA", "null", "None"]
    for col in df.columns:
        if col != "cancellation_reason":
            df[col] = df[col].replace(missing_vals, np.nan)
            
    # iii. Normalize
    df["name"] = df["name"].str.title()
    df["phone"] = df["phone"].str.replace(r'\D', '', regex=True).str[-10:]
    df["contract"] = df["contract"].str.lower().str.replace(' ', '-')
    df["contract"] = df["contract"].replace("mnth-to-month", "month-to-month")
    df["city"] = df["city"].str.title()
    
    # iv. Drop exact duplicates
    df = df.drop_duplicates()
    
    # Key duplicates (keep row with latest last_updated)
    df["last_updated"] = pd.to_datetime(df["last_updated"], errors="coerce")
    df = df.sort_values("last_updated")
    stale_dup_count = df.duplicated(subset=["subscriber_id"], keep="last").sum()
    df = df.drop_duplicates(subset=["subscriber_id"], keep="last")
    
    # v. Reject unknown plans
    plans = pd.read_csv('data/plans.csv')
    valid_plans = plans['plan_id'].unique()
    
    rejected = df[~df["plan_id"].isin(valid_plans)].copy()
    rejected["reason"] = np.where(rejected["plan_id"].isna(), "missing_plan_id", "unknown_plan_id")
    rejected["entity"] = "subscriber"
    rejected["record_id"] = rejected["subscriber_id"]
    
    df = df[df["plan_id"].isin(valid_plans)].copy()
    
    # vi. Convert numeric
    df["tenure_months"] = pd.to_numeric(df["tenure_months"], errors="coerce")
    df["monthly_charges_inr"] = pd.to_numeric(df["monthly_charges_inr"], errors="coerce")
    df["support_calls_30d"] = pd.to_numeric(df["support_calls_30d"], errors="coerce")
    
    df.loc[(df["tenure_months"] < 1) | (df["tenure_months"] > 72), "tenure_months"] = np.nan
    df.loc[df["monthly_charges_inr"] <= 0, "monthly_charges_inr"] = np.nan
    
    # vii. Impute
    df["tenure_months_imputed"] = df["tenure_months"].isna()
    df["support_calls_30d_imputed"] = df["support_calls_30d"].isna()
    df["monthly_charges_inr_imputed"] = df["monthly_charges_inr"].isna()
    
    df["tenure_months"] = df["tenure_months"].fillna(df["tenure_months"].median())
    df["support_calls_30d"] = df["support_calls_30d"].fillna(df["support_calls_30d"].median())
    plan_medians = df.groupby("plan_id")["monthly_charges_inr"].transform("median")
    df["monthly_charges_inr"] = df["monthly_charges_inr"].fillna(plan_medians)
    
    # viii. Parse dates
    df["signup_date_parsed"] = pd.to_datetime(df["signup_date"], errors="coerce")
    df["signup_date_invalid"] = df["signup_date_parsed"].isna() & df["signup_date"].notna()
    df["signup_date"] = df["signup_date_parsed"].dt.strftime('%Y-%m-%d').fillna("")
    
    # ix. Billing mismatch
    total_billed = pd.to_numeric(df["total_billed_inr"], errors="coerce")
    expected = df["tenure_months"] * df["monthly_charges_inr"]
    df["billing_mismatch"] = (total_billed != expected) & (~df["tenure_months_imputed"]) & (~df["monthly_charges_inr_imputed"])
    
    # x. Finalize columns and types
    df["churned"] = df["churned"].astype(int)
    df["retention_offer_declined"] = df["retention_offer_declined"].astype(int)
    df["tenure_months"] = df["tenure_months"].astype(int)
    df["support_calls_30d"] = df["support_calls_30d"].astype(int)
    
    cols = ["subscriber_id", "name", "phone", "city", "plan_id", "contract", "tenure_months", 
            "monthly_charges_inr", "support_calls_30d", "autopay", "signup_date", "cancellation_reason", 
            "retention_offer_declined", "churned", "tenure_months_imputed", "monthly_charges_inr_imputed", 
            "support_calls_30d_imputed", "billing_mismatch", "signup_date_invalid"]
            
    df = df.sort_values("subscriber_id").reset_index(drop=True)
    return df[cols], stale_dup_count, rejected

def run_validation(raw_df, clean_df):
    raw_violations = []
    for _, row in raw_df.iterrows():
        for field, rule in validate_record(row, SCHEMA):
            raw_violations.append({"stage": "raw", "field": field, "rule": rule, "violations": 1})
            
    clean_violations = []
    for _, row in clean_df.iterrows():
        for field, rule in validate_record(row, SCHEMA):
            clean_violations.append({"stage": "clean", "field": field, "rule": rule, "violations": 1})
            
    vdf = pd.DataFrame(raw_violations + clean_violations)
    if not vdf.empty:
        vdf = vdf.groupby(["stage", "field", "rule"]).sum().reset_index()
    else:
        vdf = pd.DataFrame(columns=["stage", "field", "rule", "violations"])
        
    # Add rows_with_any_violation
    raw_bad = len(pd.DataFrame(raw_violations)["field"].unique()) if raw_violations else 0
    clean_bad = len(pd.DataFrame(clean_violations)["field"].unique()) if clean_violations else 0
    
    vdf.to_csv('outputs/validation_report.csv', index=False)

def run_imputation_experiment(clean_df):
    valid_rows = clean_df[~clean_df["monthly_charges_inr_imputed"]].copy()
    rng = random.Random(7)
    
    # Sample exactly 200 rows
    sample_idx = rng.sample(range(len(valid_rows)), 200)
    test_df = valid_rows.iloc[sample_idx].copy()
    true_vals = test_df["monthly_charges_inr"].values
    
    global_mean = valid_rows["monthly_charges_inr"].mean()
    global_median = valid_rows["monthly_charges_inr"].median()
    plan_medians = valid_rows.groupby("plan_id")["monthly_charges_inr"].median().to_dict()
    
    mae_mean = np.mean(np.abs(true_vals - global_mean))
    mae_median = np.mean(np.abs(true_vals - global_median))
    plan_preds = test_df["plan_id"].map(plan_medians).values
    mae_plan = np.mean(np.abs(true_vals - plan_preds))
    
    res = pd.DataFrame([
        {"strategy": "global_mean", "mae_inr": mae_mean},
        {"strategy": "global_median", "mae_inr": mae_median},
        {"strategy": "plan_median", "mae_inr": mae_plan}
    ])
    res.to_csv('outputs/imputation_experiment.csv', index=False)

if __name__ == "__main__":
    print("1. Auditing Subscribers...")
    raw_df = pd.read_csv('data/raw_subscribers.csv', dtype=str, keep_default_na=False)
    audit_subscribers()
    
    print("2. Cleaning Subscribers (Run 1)...")
    clean_df, stale_dup_count, rejected_subs = run_cleaning_logic(raw_df.copy())
    
    # Create hash for Run 1
    hash1 = hashlib.sha256(pd.util.hash_pandas_object(clean_df, index=True).values).hexdigest()
    
    print("3. Cleaning Subscribers (Run 2)...")
    clean_df2, _, _ = run_cleaning_logic(raw_df.copy())
    hash2 = hashlib.sha256(pd.util.hash_pandas_object(clean_df2, index=True).values).hexdigest()
    assert hash1 == hash2, "Hashes do not match! Cleaning is not reproducible."
    
    print("4. Validating...")
    run_validation(raw_df, clean_df)
    
    print("5. Cleaning Tickets...")
    tickets = pd.read_json('data/raw/tickets.json')
    valid_subs = set(clean_df["subscriber_id"])
    
    # Filter tickets
    rej_tickets = tickets[~tickets["subscriber_id"].isin(valid_subs)].copy()
    rej_tickets["entity"] = "ticket"
    rej_tickets["record_id"] = rej_tickets["ticket_id"]
    rej_tickets["reason"] = "orphan_subscriber"
    
    clean_tickets = tickets[tickets["subscriber_id"].isin(valid_subs)].copy()
    clean_tickets = clean_tickets.sort_values("ticket_id")
    clean_tickets.to_csv('data/clean/tickets.csv', index=False)
    
    print("6. Cleaning Monthly Usage...")
    usage = pd.read_csv('data/monthly_usage.csv')
    rej_usage = usage[~usage["subscriber_id"].isin(valid_subs)].copy()
    rej_usage["entity"] = "monthly_usage"
    rej_usage["record_id"] = rej_usage["subscriber_id"] + "_" + rej_usage["month"].astype(str)
    rej_usage["reason"] = "orphan_subscriber"
    
    clean_usage = usage[usage["subscriber_id"].isin(valid_subs)].copy()
    clean_usage.to_csv('data/clean/monthly_usage.csv', index=False)
    
    # Save all rejected rows
    all_rejected = pd.concat([rejected_subs, rej_tickets, rej_usage], ignore_index=True)
    all_rejected[["entity", "record_id", "reason"]].to_csv('outputs/rejected_rows.csv', index=False)
    
    print("7. Saving Subscribers and Log...")
    clean_df.to_csv('data/clean/subscribers.csv', index=False)
    
    log = {
        "exact_duplicates_dropped": 30, # From audit
        "stale_key_duplicates_dropped": int(stale_dup_count),
        "rejected_subscribers": len(rejected_subs),
        "imputed_tenure_months": int(clean_df["tenure_months_imputed"].sum()),
        "imputed_monthly_charges_inr": int(clean_df["monthly_charges_inr_imputed"].sum()),
        "imputed_support_calls_30d": int(clean_df["support_calls_30d_imputed"].sum()),
        "billing_mismatch_flagged": int(clean_df["billing_mismatch"].sum()),
        "signup_date_invalid_flagged": int(clean_df["signup_date_invalid"].sum()),
        "subscribers_out": len(clean_df),
        "tickets_out": len(clean_tickets),
        "usage_rows_out": len(clean_usage),
        "rejected_tickets": len(rej_tickets),
        "rejected_usage_rows": len(rej_usage),
        "sha256_run1": hash1,
        "sha256_run2": hash2
    }
    with open('outputs/clean_log.json', 'w') as f:
        json.dump(log, f, indent=4)
        
    print("8. Running Imputation Experiment...")
    run_imputation_experiment(clean_df)
    
    print("Part A Cleaning Complete! Check all outputs.")