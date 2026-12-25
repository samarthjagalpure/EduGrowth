CREATE INDEX IF NOT EXISTS calls_timeline ON interactions(lead_id,call_done_date,interaction_id);
CREATE INDEX IF NOT EXISTS by_source ON education(source,tier);
DROP VIEW IF EXISTS lead_results;
CREATE VIEW lead_results AS
SELECT l.lead_id,l.lead_gen_source,a.cycle,a.snr_sm_id,a.jnr_sm_id,
       a.first_days,a.won_days,CASE WHEN a.won_days IS NULL THEN 0 ELSE 1 END AS won
FROM leads l JOIN assignments a ON a.lead_id=l.lead_id;

-- Reconstruct the funnel directly from event rows. Keep uncalled enquiries.
DROP VIEW IF EXISTS funnel_by_lead;
CREATE VIEW funnel_by_lead AS
SELECT l.lead_id, l.lead_gen_source, a.cycle, a.jnr_sm_id,
       COUNT(i.interaction_id) AS calls,
       SUM(CASE WHEN i.call_status='successful' THEN 1 ELSE 0 END) AS successful,
       MAX(CASE WHEN i.lead_stage='lead' THEN 1 ELSE 0 END) AS attempted,
       MAX(CASE WHEN i.lead_stage='awareness' THEN 1 ELSE 0 END) AS awareness,
       MAX(CASE WHEN i.lead_stage='consideration' THEN 1 ELSE 0 END) AS consideration,
       MAX(CASE WHEN i.lead_stage='conversion' AND i.call_reason='successful_conversion' THEN 1 ELSE 0 END) AS conversion,
       MAX(CASE WHEN d.lead_id IS NOT NULL THEN 1 ELSE 0 END) AS demo,
       MIN(i.call_done_date) AS first_call,
       MIN(CASE WHEN i.call_reason='successful_conversion' AND i.lead_stage='conversion' THEN i.call_done_date END) AS won_on
FROM leads l JOIN assignments a ON l.lead_id=a.lead_id
LEFT JOIN interactions i ON l.lead_id=i.lead_id
LEFT JOIN demos d ON l.lead_id=d.lead_id
GROUP BY l.lead_id,l.lead_gen_source,a.cycle,a.jnr_sm_id;

DROP VIEW IF EXISTS channel_performance;
CREATE VIEW channel_performance AS
SELECT lead_gen_source,cycle,COUNT(*) AS registered,SUM(attempted) AS attempted,
       SUM(awareness) AS aware,SUM(consideration) AS considering,SUM(conversion) AS admissions,
       SUM(demo) AS viewers,SUM(calls) AS attempts
FROM funnel_by_lead GROUP BY lead_gen_source,cycle;

DROP VIEW IF EXISTS manager_performance;
CREATE VIEW manager_performance AS
SELECT jnr_sm_id,COUNT(*) AS registered,SUM(calls) AS calls,SUM(successful) AS successful,
       SUM(conversion) AS admissions FROM funnel_by_lead GROUP BY jnr_sm_id;

DROP VIEW IF EXISTS rejection_summary;
CREATE VIEW rejection_summary AS
SELECT drop_stage,reason,COUNT(*) AS rejected FROM rejections GROUP BY drop_stage,reason;

DROP VIEW IF EXISTS engagement_summary;
CREATE VIEW engagement_summary AS
SELECT source,tier,COUNT(*) AS prospects,SUM(converted) AS conversions,
       COUNT(score) AS scored,AVG(score) AS mean_score FROM education GROUP BY source,tier;
