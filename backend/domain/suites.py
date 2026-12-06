from core.errors import DomainError

from .retrieval import normalize, tokens

SUMMARY = """
    SELECT s.*, (SELECT count(*) FROM suite_queries WHERE suite_code = s.code) AS query_count,
                (SELECT count(*) FROM suite_corpus WHERE suite_code = s.code) AS corpus_size
    FROM judgment_suites s
"""


def list_suites(conn):
    return conn.execute(SUMMARY + " ORDER BY code").fetchall()


def state(conn, code, *, lock=False):
    statement = "SELECT status FROM judgment_suites WHERE code = %s"
    if lock:
        statement += " FOR UPDATE"
    row = conn.execute(statement, (code,)).fetchone()
    if row is None:
        raise DomainError(404, "标注集不存在")
    return row["status"]


def suites_info(conn, code):
    return conn.execute(SUMMARY + " WHERE code = %s", (code,)).fetchone()


def register(conn, change):
    conn.execute("""
        INSERT INTO judgment_suites (code, title) VALUES (%(code)s, %(title)s)
    """, change.model_dump())
    return suites_info(conn, change.code)


def judgments(conn, code):
    state(conn, code)
    return conn.execute("""
        SELECT q.query, q.inquiry_count, j.page_slug, j.relevance
        FROM suite_queries q JOIN page_judgments j ON j.query_id = q.id
        WHERE q.suite_code = %s ORDER BY q.query, j.page_slug
    """, (code,)).fetchall()


def judge(conn, code, item):
    if state(conn, code, lock=True) != "editing":
        raise DomainError(409, "已冻结的标注集只能读取，须另建版本修订")
    query = normalize(item.query)
    if not tokens(query):
        raise DomainError(422, "标注查询至少需要一个有效词项")
    if item.inquiry_count is None:
        conn.execute("""
            INSERT INTO suite_queries (suite_code, query) VALUES (%s, %s)
            ON CONFLICT (suite_code, query) DO NOTHING
        """, (code, query))
    else:
        conn.execute("""
            INSERT INTO suite_queries (suite_code, query, inquiry_count) VALUES (%s, %s, %s)
            ON CONFLICT (suite_code, query) DO UPDATE SET inquiry_count = EXCLUDED.inquiry_count
        """, (code, query, item.inquiry_count))
    current = conn.execute("""
        SELECT inquiry_count FROM suite_queries WHERE suite_code = %s AND query = %s
    """, (code, query)).fetchone()
    return conn.execute("""
        INSERT INTO page_judgments (query_id, page_slug, relevance)
        SELECT id, %s, %s FROM suite_queries WHERE suite_code = %s AND query = %s
        ON CONFLICT (query_id, page_slug) DO UPDATE SET relevance = EXCLUDED.relevance
        RETURNING %s::text AS query, %s AS inquiry_count, page_slug, relevance
    """, (
        item.page_slug, item.relevance, code, query, query, current["inquiry_count"],
    )).fetchone()


def set_inquiries(conn, code, query, count):
    """Adjust the consultation volume for an existing query; allowed while editing or frozen."""
    state(conn, code)
    normalized = normalize(query)
    if not tokens(normalized):
        raise DomainError(422, "查询至少需要一个有效词项")
    row = conn.execute("""
        UPDATE suite_queries SET inquiry_count = %s
        WHERE suite_code = %s AND query = %s RETURNING id
    """, (count, code, normalized)).fetchone()
    if row is None:
        raise DomainError(404, "该标注集没有这条查询")
    return suites_info(conn, code)


def freeze(conn, code):
    if state(conn, code, lock=True) != "editing":
        raise DomainError(409, "标注集已经冻结")
    coverage = conn.execute("""
        SELECT q.id, count(j.page_slug) AS grades,
               count(j.page_slug) FILTER (WHERE j.relevance > 0) AS positives
        FROM suite_queries q LEFT JOIN page_judgments j ON j.query_id = q.id
        WHERE q.suite_code = %s GROUP BY q.id
    """, (code,)).fetchall()
    if len(coverage) < 2 or any(row["grades"] < 2 or row["positives"] < 1 for row in coverage):
        raise DomainError(409, "冻结需要至少两条查询，每条至少标注两页并含一个相关页面")
    conn.execute("""
        INSERT INTO suite_corpus (suite_code, page_slug) SELECT %s, slug FROM campus_pages
    """, (code,))
    conn.execute("UPDATE judgment_suites SET status = 'frozen' WHERE code = %s", (code,))
    return suites_info(conn, code)
