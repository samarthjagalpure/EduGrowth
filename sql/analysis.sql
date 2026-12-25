-- Run after loading the six tables. The same queries run on MySQL 8 and SQLite 3.25+.
-- 01 Registered population
SELECT COUNT(*) AS registered FROM leads;
-- 02 Reach
SELECT COUNT(DISTINCT lead_id) AS attempted, COUNT(DISTINCT CASE WHEN success=1 THEN lead_id END) AS reached FROM interactions;
-- 03 Assignment without a call
SELECT a.lead_id,a.jnr_sm_id FROM assignments a LEFT JOIN interactions i USING(lead_id) WHERE i.lead_id IS NULL;
-- 04 Source conversion, including leads with no calls
WITH won AS (SELECT DISTINCT lead_id FROM interactions WHERE lead_stage='conversion')
SELECT l.lead_gen_source, COUNT(*) AS leads_n, COUNT(w.lead_id) AS wins, ROUND(100.0*COUNT(w.lead_id)/COUNT(*),2) AS rate_pct FROM leads l LEFT JOIN won w ON w.lead_id=l.lead_id GROUP BY l.lead_gen_source ORDER BY rate_pct DESC;
-- 05 City mix
SELECT current_city,COUNT(*) AS n FROM leads GROUP BY current_city ORDER BY n DESC;
-- 06 Educational background
SELECT current_education, COUNT(*) AS n FROM leads GROUP BY current_education;
-- 07 Funnel reach
SELECT lead_stage, COUNT(DISTINCT lead_id) AS reached FROM interactions GROUP BY lead_stage ORDER BY reached DESC;
-- 08 Stage losses
SELECT drop_stage,reason,COUNT(*) AS n FROM rejections GROUP BY drop_stage,reason ORDER BY n DESC;
-- 09 Share of recorded rejections
SELECT reason, COUNT(*) AS n,ROUND(100.0*COUNT(*)/SUM(COUNT(*)) OVER(),2) AS share_pct FROM rejections GROUP BY reason;
-- 10 Call outcomes
SELECT call_reason,COUNT(*) AS attempts,ROUND(100*AVG(success),2) AS success_pct FROM interactions GROUP BY call_reason;
-- 11 Repeated records
SELECT jnr_sm_id, SUM(repeat_flag) AS repeated,COUNT(*) AS attempts FROM interactions GROUP BY jnr_sm_id;
-- 12 First contact attempt, excluding leads without a call
SELECT a.lead_id,a.assigned_date,MIN(i.call_done_date) AS first_attempt FROM assignments a JOIN interactions i USING(lead_id) GROUP BY a.lead_id,a.assigned_date;
-- 13 Manager workload
SELECT snr_sm_id, jnr_sm_id,COUNT(*) AS n FROM assignments GROUP BY snr_sm_id,jnr_sm_id;
-- 14 Cycle mix
SELECT cycle, COUNT(*) AS assigned FROM assignments GROUP BY cycle;
-- 15 Manager conversions
WITH w AS (SELECT DISTINCT lead_id FROM interactions WHERE lead_stage='conversion')
SELECT a.jnr_sm_id,COUNT(*) AS n,COUNT(w.lead_id) AS wins, ROUND(100.0*COUNT(w.lead_id)/COUNT(*),2) AS pct FROM assignments a LEFT JOIN w ON w.lead_id=a.lead_id GROUP BY a.jnr_sm_id;
-- 16 Follow-up sequence. Source order only breaks same-day ties
SELECT lead_id,call_done_date,LAG(call_done_date) OVER(PARTITION BY lead_id ORDER BY call_done_date,interaction_id) AS prior_date,gap_days FROM interactions;
-- 17 Gaps by manager
SELECT jnr_sm_id,AVG(gap_days) AS mean_days FROM interactions GROUP BY jnr_sm_id;
-- 18 Demo language
SELECT language,COUNT(*) AS viewers,AVG(watch_pct) AS avg_valid_watch FROM demos GROUP BY language;
-- 19 Demo anomalies
SELECT lead_id, watched_percentage FROM demos WHERE watch_valid=0;
-- 20 Engagement outcomes
WITH w AS (SELECT DISTINCT lead_id FROM interactions WHERE lead_stage='conversion')
SELECT d.engagement,COUNT(*) AS n, COUNT(w.lead_id) AS wins FROM demos d LEFT JOIN w ON d.lead_id=w.lead_id GROUP BY d.engagement;
-- 21 First successful call
SELECT lead_id,MIN(call_done_date) AS first_success FROM interactions WHERE success=1 GROUP BY lead_id;
-- 22 Number of days on which attempts were logged
SELECT lead_id,COUNT(DISTINCT call_done_date) AS active_days FROM interactions GROUP BY lead_id;
-- 23 Education baseline
SELECT COUNT(*) AS leads_n,SUM(converted) AS wins,AVG(converted) AS rate FROM education;
-- 24 Source ranking with sample sizes
SELECT source,COUNT(*) AS n,AVG(converted) AS rate,DENSE_RANK() OVER(ORDER BY AVG(converted) DESC) AS rate_rank FROM education GROUP BY source HAVING COUNT(*)>=50;
-- 25 Observed outcomes by tier
SELECT tier,COUNT(*) AS n,AVG(score) AS avg_score,AVG(converted) AS rate FROM education GROUP BY tier;
-- 26 Occupations
SELECT occupation,COUNT(*) AS n,SUM(converted) AS wins FROM education GROUP BY occupation;
-- 27 Specialization interest
SELECT specialization,COUNT(*) AS n,AVG(converted) AS rate FROM education GROUP BY specialization ORDER BY n DESC;
-- 28 Incomplete observations
SELECT source,COUNT(*) AS n FROM education WHERE tier='Unscored' GROUP BY source;
-- 29 Engagement by source
SELECT source, AVG(visits) AS mean_visits,AVG(seconds) AS mean_seconds,AVG(pages) AS mean_pages FROM education GROUP BY source;
-- 30 Largest groups within each source
WITH q AS (SELECT source,occupation, COUNT(*) AS n FROM education GROUP BY source,occupation),
r AS (SELECT q.*,ROW_NUMBER() OVER(PARTITION BY source ORDER BY n DESC,occupation) AS pos FROM q)
SELECT * FROM r WHERE pos<=3;
-- 31 Contrast opt-out counts, never use score as permission to contact
SELECT no_call,no_email,COUNT(*) AS n FROM education GROUP BY no_call,no_email;
-- 32 Sensitivity to exact repeats
SELECT AVG(success) AS raw_rate,AVG(CASE WHEN repeat_flag=0 THEN success END) AS distinct_rate FROM interactions;
-- 33 Compare managers against a lead-weighted team average
WITH teams AS (
 SELECT snr_sm_id,jnr_sm_id,COUNT(*) AS n,SUM(won) AS wins,
 SUM(SUM(won)) OVER(PARTITION BY snr_sm_id)*1.0/SUM(COUNT(*)) OVER(PARTITION BY snr_sm_id) AS team_rate
 FROM lead_results GROUP BY snr_sm_id,jnr_sm_id)
SELECT *,1.0*wins/n AS manager_rate FROM teams WHERE 1.0*wins/n>team_rate;
-- 34 Variation by channel across all assignment cycles
WITH rates AS (SELECT lead_gen_source,cycle,AVG(won) AS rate,COUNT(*) AS n
 FROM lead_results GROUP BY lead_gen_source,cycle)
SELECT lead_gen_source,MIN(n) AS smallest_cell,MAX(rate)-MIN(rate) AS rate_range
 FROM rates GROUP BY lead_gen_source HAVING COUNT(*)=(SELECT COUNT(DISTINCT cycle) FROM assignments) ORDER BY rate_range;
-- 35 Cumulative conversion as a share of assignments, including leads without calls
SELECT cycle,COUNT(*) AS assigned,
 AVG(CASE WHEN won_days<=3 THEN 1 ELSE 0 END) AS day3,
 AVG(CASE WHEN won_days<=7 THEN 1 ELSE 0 END) AS day7,
 AVG(CASE WHEN won_days<=10 THEN 1 ELSE 0 END) AS day10, AVG(won) AS full_period
 FROM lead_results GROUP BY cycle;
-- 36 Where each source loses the most leads by count
WITH losses AS (
 SELECT l.lead_gen_source,r.drop_stage,COUNT(*) AS n,
 DENSE_RANK() OVER(PARTITION BY l.lead_gen_source ORDER BY COUNT(*) DESC) AS pos,
 COUNT(*)*1.0/SUM(COUNT(*)) OVER(PARTITION BY l.lead_gen_source) AS loss_share
 FROM rejections r JOIN leads l USING(lead_id) GROUP BY l.lead_gen_source,r.drop_stage)
SELECT * FROM losses WHERE pos=1;
-- 37 Response delay is observational
WITH buckets AS (SELECT CASE WHEN first_days IS NULL THEN 'No attempt' WHEN first_days=0 THEN 'Same day'
 WHEN first_days=1 THEN 'Next day' WHEN first_days<=3 THEN '2-3 days' ELSE '4+ days' END AS delay_group,won FROM lead_results)
SELECT delay_group,COUNT(*) AS n,AVG(won) AS conversion_rate FROM buckets GROUP BY delay_group;
