# Data dictionary and model

## Relational layer

```mermaid
erDiagram
 LEADS ||--|| ASSIGNMENTS : receives
 LEADS ||--o{ INTERACTIONS : records
 LEADS ||--o| DEMOS : watches
 LEADS ||--o| REJECTIONS : reports
```

| Table | Key and grain | Fields |
|---|---|---|
| leads | lead_id, one enquiry | age, gender, current_city, current_education and parent_occupation come from the registration. lead_gen_source is the acquisition channel. |
| assignments | lead_id, one assignment | snr_sm_id and jnr_sm_id are the senior and junior managers. assigned_date starts elapsed time. cycle identifies the batch. first_days and won_days are elapsed days until the first attempt and conversion. Missing means no event. |
| interactions | interaction_id, one recorded attempt | lead_id and jnr_sm_id identify the participants. lead_stage, call_status and call_reason describe the event. call_done_date has day precision. success is a 0/1 indicator. repeat_flag marks identical rows after the first. gap_days measures elapsed days since the previous recorded attempt. |
| demos | lead_id, one viewer | demo_watched_date and language describe the session. watched_percentage is raw. watch_valid checks 0 to 100. watch_pct excludes anomalies from averages. engagement is a watch band. |
| rejections | lead_id, one reported exit | drop_stage comes from the one populated rejection field. reason combines equivalent affordability spellings. Empty fields at other stages are expected. |
| education | prospect_key, one independent prospect | source, occupation and specialization are reported categories. visits, seconds and pages measure site visits, total time and page views per visit. converted is the outcome. no_call and no_email are opt-outs. score and tier describe website activity. Never join these prospects to sales leads. |

The SQL view lead_results preserves every assigned lead. The reporting file sales.csv adds stage flags, demo, outcome, distinct contact status, counts and elapsed days. early means conversion within ten calendar days of assignment including day 10. First-attempt averages exclude two leads with no attempt. Mean gaps divide the sum of elapsed gaps by the total number of gaps. Registration conversion is 64/360. Among attempted leads it is 64/358.

## Power BI

```mermaid
erDiagram
 Managers ||--o{ Journey : owns
 Channels ||--o{ Journey : originates
 Journey ||--o{ CallLog : records
 Calendar ||--o{ CallLog : dates
```

Calendar filters attempts by call date. Journey holds one row per lead and uses a local key to filter calls. Education is independent. Fee, Budget and Target are disconnected parameters. The report uses embedded Power Query snapshots, built from the reconciled sales extract and the independent prospect and call tables. The public repository includes the report layouts and generator. Build locally to create the embedded model. See [Power BI checks](../powerbi/README.md).

## Score evaluation

Only positive activity with complete inputs receives a score. Divide visits, seconds and pages by 5, 900 and 4 respectively, cap each ratio at 1 and weight them 30/40/30. Round to one decimal. Bands start at 0, 25, 50 and 75. Do not infer purchase intent from inactivity.

The 6,914 eligible records are shuffled with seed 2026. The first 1,382 are held out. Compare the top fifth rounded up, using seeded order for ties. Weights are balanced (30/40/30), approximately equal (33/34/33) and time-focused (25/50/25). The time-focused ranking captures 795 of 2,044 development conversions and 200 of 501 held-out conversions. Lift is the selected conversion rate divided by the eligible comparison rate. Sample-specific channel results require 50 observations. Inspect output/ranking.csv for all comparisons.

The historical sample was explored before splitting and timestamps are missing. These retrospective comparisons cannot establish out-of-time predictive accuracy. The statistical analysis includes Wilson intervals, a five-channel chi-square test, descriptive distributions, interquartile ranges and Spearman correlations. Associations do not identify causes.

## Refresh checks

The SQL event view retains leads with no attempts. Each stage flag, first contact attempt delay, conversion delay, day-10 outcome and call count is compared by lead ID. The engagement view is compared by source and tier. Reordered reason fields retain their meaning because headers define the exit stage. Inconsistent dates, unmatched outcomes and a changed reference file stop publication.

For the sample stability check, seeds 0–299 each shuffle eligible prospects. Each sample contains 1,382 records. The selected 277 are ranked using the capped rules or uncapped seconds alone. Ties keep the shuffled order. These overlapping samples describe sensitivity to the split. The data do not contain an independent future cohort.
