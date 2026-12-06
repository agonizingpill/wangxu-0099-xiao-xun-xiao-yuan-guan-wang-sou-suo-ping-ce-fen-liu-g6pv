CREATE TABLE offline_evaluations (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    suite_code text NOT NULL REFERENCES judgment_suites,
    baseline text NOT NULL REFERENCES ranking_profiles,
    candidate text NOT NULL REFERENCES ranking_profiles CHECK (candidate <> baseline),
    depth integer NOT NULL CHECK (depth BETWEEN 1 AND 10),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'scored')),
    job_id bigint UNIQUE REFERENCES jobs
);
CREATE TABLE query_scores (
    evaluation_id bigint NOT NULL REFERENCES offline_evaluations,
    query_id bigint NOT NULL REFERENCES suite_queries,
    arm text NOT NULL CHECK (arm IN ('baseline', 'candidate')),
    ranking text[] NOT NULL,
    ndcg double precision NOT NULL CHECK (ndcg BETWEEN 0 AND 1),
    PRIMARY KEY (evaluation_id, query_id, arm)
);
