ALTER TABLE campus_pages
    ADD COLUMN size_bytes bigint NOT NULL DEFAULT 0 CHECK (size_bytes >= 0);

ALTER TABLE suite_queries
    ADD COLUMN inquiry_count bigint NOT NULL DEFAULT 0 CHECK (inquiry_count >= 0);

CREATE TABLE offline_bundles (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    suite_code text NOT NULL REFERENCES judgment_suites,
    profile text NOT NULL REFERENCES ranking_profiles,
    title_weight integer NOT NULL CHECK (title_weight BETWEEN 0 AND 10),
    summary_weight integer NOT NULL CHECK (summary_weight BETWEEN 0 AND 10),
    capacity_bytes bigint NOT NULL CHECK (capacity_bytes >= 0),
    version integer NOT NULL CHECK (version >= 1),
    status text NOT NULL DEFAULT 'installing'
        CHECK (status IN ('installing', 'ready', 'retired')),
    total_bytes bigint NOT NULL DEFAULT 0 CHECK (total_bytes >= 0),
    query_count integer NOT NULL DEFAULT 0 CHECK (query_count >= 0),
    covered_queries integer NOT NULL DEFAULT 0 CHECK (covered_queries >= 0),
    top1_queries integer NOT NULL DEFAULT 0 CHECK (top1_queries >= 0),
    covered_inquiries bigint NOT NULL DEFAULT 0 CHECK (covered_inquiries >= 0),
    top1_inquiries bigint NOT NULL DEFAULT 0 CHECK (top1_inquiries >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    activated_at timestamptz,
    retired_at timestamptz,
    UNIQUE (suite_code, version)
);

CREATE TABLE offline_bundle_pages (
    bundle_id bigint NOT NULL REFERENCES offline_bundles,
    page_slug text NOT NULL REFERENCES campus_pages,
    size_bytes bigint NOT NULL CHECK (size_bytes >= 0),
    title text NOT NULL,
    summary text NOT NULL,
    destination text NOT NULL,
    position integer NOT NULL CHECK (position >= 1),
    installed_at timestamptz,
    PRIMARY KEY (bundle_id, page_slug),
    UNIQUE (bundle_id, position)
);

-- 每个标注集最多只有一个完整版本对外服务。换包期间旧版本仍是 ready。
CREATE UNIQUE INDEX offline_bundles_one_ready
    ON offline_bundles (suite_code) WHERE status = 'ready';
