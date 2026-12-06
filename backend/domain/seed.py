from .suites import freeze


def seed(conn):
    with conn.cursor() as cursor:
        cursor.executemany("""
            INSERT INTO campus_pages (slug, title, summary, destination, size_bytes)
            VALUES (%s, %s, %s, %s, %s) ON CONFLICT (slug) DO NOTHING
        """, [
            ("records-office", "Academic records", "Transcript request for students and alumni.",
             "/records/transcripts", 5200),
            ("transcript-news", "Transcript request changes", "Historical notice from the campus newspaper.",
             "/news/old-notice", 800),
            ("department-facilities", "Department facilities", "Lab access badge for enrolled students.",
             "/facilities/lab", 6100),
            ("lab-news", "Lab access story", "Editorial photo report from campus news.",
             "/news/lab-story", 600),
        ])
        cursor.executemany("""
            INSERT INTO ranking_profiles (code, title_weight, summary_weight)
            VALUES (%s, %s, %s) ON CONFLICT (code) DO NOTHING
        """, [("title-first", 4, 0), ("service-summary", 1, 5), ("title-only-v2", 2, 0)])
    if conn.execute("SELECT 1 FROM judgment_suites WHERE code = 'student-services'").fetchone() is not None:
        return
    conn.execute("""
        INSERT INTO judgment_suites (code, title) VALUES ('student-services', '学生事务常用查询')
    """)
    for query, inquiries, pages in (
        ("transcript request", 1600, [("records-office", 3), ("transcript-news", 1)]),
        ("lab access", 900, [("department-facilities", 3), ("lab-news", 1)]),
    ):
        qid = conn.execute("""
            INSERT INTO suite_queries (suite_code, query, inquiry_count)
            VALUES ('student-services', %s, %s) RETURNING id
        """, (query, inquiries)).fetchone()["id"]
        with conn.cursor() as cursor:
            cursor.executemany("""
                INSERT INTO page_judgments (query_id, page_slug, relevance) VALUES (%s, %s, %s)
            """, [(qid, page, grade) for page, grade in pages])
    freeze(conn, "student-services")
