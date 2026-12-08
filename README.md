# airtel capstone
Airtel Churn and Care Analytics Capstone 
## Part A: Ingest, Validate, and Clean

**A-1. Name the three audit findings that would distort a churn model the most if left alone, and say why, citing values from audit_report.csv.**
The three most distorting findings are:
1. `exact_duplicate_rows` (30 rows): Leaving these in would over-represent specific customers, skewing the churn rate.
2. `tenure_out_of_range` (6 rows) & `monthly_charges_not_positive` (8 rows): These are corrupt numeric values that would break any statistical model or distance calculations.
3. `billing_total_mismatch` (90 rows): This indicates a mismatch between expected and actual billing, which could be a strong false predictor for churn if not flagged, as it represents a billing error rather than a user behavior.

**A-2. Trade-off. Using the three MAE values, state which imputation you used for monthly_charges_inr, what a wrong choice would have cost in rupees per subscriber, and one situation in which the choice you rejected would be better.**
I used the **plan_median** strategy for imputing `monthly_charges_inr`. The MAE for `plan_median` was 50.25 INR, compared to 194.38 INR for `global_mean` and 187.15 INR for `global_median`. Choosing the wrong global mean strategy would have cost an extra 144.13 INR per subscriber in error. However, the `global_mean` would be better if the dataset had very few missing values or if the missingness was completely at random across all plans, as it is simpler to calculate.