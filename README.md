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

### Part D: Churn Model, Leakage Check and Outreach Threshold

**D-1. Which columns are leaks and why (what they record, and when, relative to the moment of prediction)? What single check in production would catch a similar column early?**
The leaks are `retention_offer_declined` and `cancellation_reason`. These are leaks because they are only recorded *after* a customer has already decided to cancel their subscription. If we use them to predict churn, the model is just "cheating" by looking at the answer key. 
A simple production check to catch this is a **time-based validation**: ensuring that the timestamp of the feature data strictly precedes the timestamp of the target event (churn) for every row.

**D-2. Trade-off. Using model_comparison.csv, which model would you ship, which two did you reject and for what measured reason, and what does your pick cost (interpretability, speed, risk of overfitting)?**
I would ship the **lr (Logistic Regression)** model because it has the highest cross-validated AUC of **0.879**. I would reject **dt_entropy** because its training accuracy is **1.000** but its cross-validated AUC is only **0.681**, which proves it is overfitting (memorizing) the training data rather than learning generalizable patterns. I would also reject **rf_100** because it takes significantly longer to train (**0.93 seconds** compared to LR's **0.06 seconds**) and is a "black box" model that is harder for business stakeholders to interpret. My pick (Logistic Regression) costs us the ability to capture complex nonlinear relationships, but it gives us speed and highly interpretable coefficients.

**D-3. Trade-off. Using imbalance_comparison.csv: accuracy goes down when recall goes up. Which strategy would you ship for a retention call list, and what does that choice cost?**
I would ship the **smote** strategy (or class_weight_balanced, as they performed identically here). The baseline `none` strategy has high accuracy (**0.8828**) but a terrible recall of only **0.3484**, meaning we are missing 65% of the people who are about to leave. SMOTE increases our recall to **0.7424**. The cost of this choice is that our precision drops from **0.6388** to **0.3740**, and our overall accuracy falls to **0.7928**. We will be calling a lot of people who weren't going to churn (false alarms), but since a call only costs INR 500 and a lost customer costs INR 4,800, it is absolutely worth making the extra calls.

**D-4. Trade-off. Using threshold_table.csv and chosen_threshold.json: how many rupees does choosing the F1-optimal threshold instead of the net-value threshold gain or lose on the 478 test subscribers, and what would change if the contact cost doubled (recompute the net value with the doubled cost over the same 13 thresholds; note that the grid stops at 0.70)?**
In my specific run, the F1-optimal threshold (0.30) and the net-value-maximizing threshold (0.30) turned out to be exactly the same. Therefore, choosing the F1-optimal threshold lost exactly **INR 0** compared to the net-value maximum, as both yielded a maximum profit of **INR 28,340** on the 478 test subscribers. 

However, if the contact cost doubled from INR 500 to INR 1,000, the economics change drastically. Because false positives (calling someone who wasn't going to churn) become much more expensive, the net value of lower thresholds would plummet. The profit-maximizing threshold would shift heavily to the right, moving all the way to **0.70** (the top of our tested grid). At a 0.70 threshold, we only call 20 people (17 true positives, 3 false positives), minimizing wasted call costs and keeping the net value positive (around INR 8,880).

**D-5. Read the coefficients: give two business actions that follow from the signs, each tied to a number in lr_coefficients.csv, and one thing the coefficients do not prove.**
1. **Action based on `contract_two-year` (Coefficient: -0.553):** Because this number is negative, it means long-term contracts are strongly associated with *lower* churn. *Business Action:* We should create targeted campaigns to upgrade month-to-month customers to two-year contracts, perhaps by offering a small discount or a free data boost.
2. **Action based on `tickets_90d` (Coefficient: 0.612):** Because this number is positive, it means customers who open more tickets are *more* likely to churn. *Business Action:* We need to audit our support quality. If customers are having to call us 3 or 4 times, our first-call resolution is failing. We should prioritize proactive outreach to anyone with more than 2 tickets in a 90-day period.
*What it does not prove:* These coefficients show **correlation, not causation**. For example, while high monthly charges (`monthly_charges_inr`, 0.972) correlate with churn, it does not prove that lowering the price will stop people from leaving—it might just mean people who were already unhappy were on the most expensive plans.