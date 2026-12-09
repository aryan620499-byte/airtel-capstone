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

### Part B: README Answers

**B-1. Trade-off. For `q07` and `q08`, say which engine (SQLite, pandas, DuckDB) you would use for a nightly job on 100 million rows and why, citing your measured seconds honestly (they come from a small table). Then state, from `q05`, the numbers that differ between `UNION` and `UNION ALL` (1,501 versus 1,261) and when each is the right one.**
For a nightly job on 100 million rows, I would use **DuckDB**. As measured in `engine_comparison.csv`, DuckDB executed q07 in [0.043422698974609375] seconds and q08 in [0.02815723419189453] seconds. Pandas took [0.01875615119934082] seconds for q07, and SQLite took [0.009182929992675781] seconds. DuckDB is an OLAP (Online Analytical Processing) engine designed specifically for fast aggregation and window functions on large datasets, whereas Pandas loads everything into memory (which will crash at 100M rows) and SQLite is row-based (slower for analytics).
From `q05`, `n_union_all` is 1,501, while `n_union` is 1,261. The difference of 240 represents subscribers who raised *both* a billing and a router ticket. `UNION ALL` is the right choice when you want to count total ticket volume/events. `UNION` is the right choice when you want to count unique subscribers (deduplicating the users who called twice).

**B-2. For each of the five failed inserts, say in one line what real mistake the constraint prevented and what would have happened downstream without it.**
1. `fk_unknown_plan`: Prevented assigning a subscriber to a non-existent plan (P99). Without it, churn models would have null features for that user.
2. `pk_duplicate`: Prevented a duplicate subscriber_id. Without it, a user could be counted twice in churn rates and billing totals.
3. `unique_phone`: Prevented two subscribers from sharing the same phone number. Without it, merging data from multiple sources could incorrectly link two different people.
4. `not_null_name`: Prevented a subscriber from having a NULL name. Without it, personalized customer service or communication would fail.
5. `fk_unknown_subscriber`: Prevented logging a ticket for a subscriber (S9999) that doesn't exist. Without it, ticket resolution metrics would be skewed by "ghost" tickets.