CREATE TABLE campus_pages (
    slug text PRIMARY KEY,
    title text NOT NULL,
    summary text NOT NULL,
    destination text NOT NULL UNIQUE
);
CREATE TABLE ranking_profiles (
    code text PRIMARY KEY,
    title_weight integer NOT NULL CHECK (title_weight BETWEEN 0 AND 10),
    summary_weight integer NOT NULL CHECK (summary_weight BETWEEN 0 AND 10),
    CHECK (title_weight + summary_weight > 0)
);
