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

### Part C: Statistical Evidence

**C-1. For each of T1 to T5, write H0, H1, why this test and not another, and the decision in one plain sentence a care manager would understand.**
*   **T1 (One-sample t-test):** H0: Mean resolution time is 24 hours. H1: Mean resolution time is not 24 hours. *Why:* We are comparing a single sample mean against a known standard. *Decision:* We reject the null hypothesis. *Manager translation:* Our average resolution time is significantly different from our 24-hour promise.
*   **T2 (Two-sample t-test):** H0: Mean resolution time on weekends equals weekdays. H1: They differ. *Why:* We are comparing two independent groups (weekday vs weekend). *Decision:* We reject the null hypothesis. *Manager translation:* Tickets take a different amount of time to resolve depending on whether they are opened on a weekend versus a weekday.
*   **T3 (Paired t-test):** H0: Mean difference in agent resolution time before/after is 0. H1: It is not 0. *Why:* We are looking at the same 30 agents measured twice (paired data). *Decision:* We reject the null hypothesis. *Manager translation:* The new process/training significantly changed how fast our agents resolve tickets.
*   **T4 (One-way ANOVA):** H0: Mean resolution time is equal across all 4 metro cities. H1: At least one city differs. *Why:* We are comparing means across more than two independent groups. *Decision:* We reject the null hypothesis. *Manager translation:* Performance is not uniform; certain cities are significantly slower than others.
*   **T5 (Chi-square):** H0: City and ticket channel are independent. H1: They are dependent. *Why:* We are testing the relationship between two categorical variables. *Decision:* We reject the null hypothesis. *Manager translation:* How customers contact us (app, call, store) depends heavily on which city they are in.

**C-2. Trade-off. From error_rates.csv: what is the Type I error rate you measured at each sample size, is the power (1 - Type II error rate) at a true mean of 28 hours, and what would it cost, in extra tickets to review, to move from 40 to 160 tickets per study?**
Looking at `error_rates.csv`, when the true mean is 24 (H0 is true), the Type I error rate (false positive) is approximately 0.05 at both n=40 and n=160, which aligns with our alpha of 0.05. When the true mean is 28 (H0 is false), the power (1 - Type II error rate) jumps from roughly 0.26 at n=40 to roughly 0.89 at n=160. Moving from 40 to 160 tickets per study means we have to review an extra 120 tickets per study, which costs more manual effort, but it drastically increases our ability to detect a real 4-hour delay (power).

**C-3. For each of the three charts write the audience, the one-sentence message with its number, and why the chart type fits that message.**
1. `chart_city_bar`: Audience is Operations Managers. Message: "Hyderabad and Mumbai have the highest average resolution times, exceeding 25 hours." Bar charts are best for comparing a single metric across discrete categories.
2. `chart_resolution_hist`: Audience is the Support Team. Message: "The vast majority of tickets are resolved in under 30 hours, but there is a long tail of outliers." Histograms show the distribution and skewness of continuous data.
3. `chart_corr_heatmap`: Audience is Data Scientists / Retention Team. Message: "Tenure and monthly charges have the strongest negative correlation with churn." Heatmaps are perfect for visualizing the magnitude and direction of relationships across many variables at once.

**C-4. Trade-off. Using outliers.csv, say which rule you would use to send slow tickets for manual review, how many tickets that sends, and what a stricter and a looser rule would cost or miss.**
I would use the **IQR 1.5 rule**, which flags 160 tickets for manual review. A looser rule (IQR 3.0) would only send 34 tickets, saving reviewer time but missing many moderately slow tickets that could frustrate customers. A stricter rule (IQR 1.0) would send 254 tickets, ensuring almost no slow ticket is missed, but costing the company significant manual review hours.