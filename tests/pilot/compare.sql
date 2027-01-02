-- SPDX-License-Identifier: MIT
-- SPDX-FileCopyrightText: Lufox Digital GmbH
-- Run only against the disposable pilot database.
BEGIN;
WITH fixture AS (INSERT INTO sessions(session_id) VALUES ('synthetic-retry') RETURNING id)
INSERT INTO session_attribution_runs(session_id,outcome,prompt_watermark,started_at,finished_at,cost_usd)
SELECT id,trial.outcome,1,now()+offset_s*interval '1 second',now()+(offset_s+duration_s)*interval '1 second',cost
FROM fixture CROSS JOIN (VALUES ('failed',0,2,0.01),('applied',5,4,0.02)) AS trial(outcome,offset_s,duration_s,cost);
SELECT count(*) AS attempts,count(*) FILTER (WHERE outcome='failed') AS failures,
sum(extract(epoch from finished_at-started_at)) AS execution_s,
extract(epoch from max(finished_at)-min(started_at)) AS elapsed_s,sum(cost_usd) AS cost
FROM session_attribution_runs WHERE session_id=(SELECT id FROM sessions WHERE session_id='synthetic-retry');
ROLLBACK;
