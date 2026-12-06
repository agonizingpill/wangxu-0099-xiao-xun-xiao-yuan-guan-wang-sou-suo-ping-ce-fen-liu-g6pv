CREATE TABLE judgment_suites (
    code text PRIMARY KEY,
    title text NOT NULL,
    status text NOT NULL DEFAULT 'editing' CHECK (status IN ('editing', 'frozen'))
);
CREATE TABLE suite_queries (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    suite_code text NOT NULL REFERENCES judgment_suites,
    query text NOT NULL,
    UNIQUE (suite_code, query)
);
CREATE TABLE page_judgments (
    query_id bigint NOT NULL REFERENCES suite_queries,
    page_slug text NOT NULL REFERENCES campus_pages,
    relevance integer NOT NULL CHECK (relevance BETWEEN 0 AND 3),
    PRIMARY KEY (query_id, page_slug)
);
CREATE TABLE suite_corpus (
    suite_code text NOT NULL REFERENCES judgment_suites,
    page_slug text NOT NULL REFERENCES campus_pages,
    PRIMARY KEY (suite_code, page_slug)
);
