EXPLAIN SELECT interaction_id, call_done_date, call_status
FROM interactions
WHERE lead_id='USR1002'
ORDER BY call_done_date, interaction_id;
