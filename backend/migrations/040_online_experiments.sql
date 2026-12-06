CREATE TABLE search_experiments (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    evaluation_id bigint NOT NULL REFERENCES offline_evaluations,
    label text NOT NULL UNIQUE,
    traffic_salt text NOT NULL,
    min_per_arm integer NOT NULL CHECK (min_per_arm >= 3),
    status text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'closed')),
    conclusion text CHECK (conclusion IN ('baseline', 'candidate', 'inconclusive')),
    CHECK ((status = 'closed') = (conclusion IS NOT NULL))
);
CREATE TABLE search_exposures (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    experiment_id bigint NOT NULL REFERENCES search_experiments,
    visitor text NOT NULL,
    arm text NOT NULL CHECK (arm IN ('baseline', 'candidate')),
    query text NOT NULL,
    ranking text[] NOT NULL,
    happened_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (experiment_id, visitor)
);
CREATE TABLE destination_clicks (
    exposure_id bigint PRIMARY KEY REFERENCES search_exposures,
    page_slug text NOT NULL REFERENCES campus_pages,
    happened_at timestamptz NOT NULL DEFAULT now()
);
