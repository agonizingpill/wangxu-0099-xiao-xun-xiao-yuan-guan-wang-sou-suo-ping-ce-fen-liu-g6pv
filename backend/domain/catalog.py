from core.errors import DomainError


def profiles(conn):
    return conn.execute("SELECT * FROM ranking_profiles ORDER BY code").fetchall()


def get_profile(conn, code):
    row = conn.execute("SELECT * FROM ranking_profiles WHERE code = %s", (code,)).fetchone()
    if row is None:
        raise DomainError(404, "检索配置不存在")
    return row


def register_profile(conn, data):
    return conn.execute("""
        INSERT INTO ranking_profiles (code, title_weight, summary_weight)
        VALUES (%(code)s, %(title_weight)s, %(summary_weight)s) RETURNING *
    """, data.model_dump()).fetchone()


def pages(conn):
    return conn.execute("SELECT * FROM campus_pages ORDER BY slug").fetchall()


def get_page(conn, slug):
    row = conn.execute("SELECT * FROM campus_pages WHERE slug = %s", (slug,)).fetchone()
    if row is None:
        raise DomainError(404, "校园页面不存在")
    return row


def register_page(conn, data):
    return conn.execute("""
        INSERT INTO campus_pages (slug, title, summary, destination, size_bytes)
        VALUES (%(slug)s, %(title)s, %(summary)s, %(destination)s, %(size_bytes)s) RETURNING *
    """, data.model_dump()).fetchone()


def resize_page(conn, slug, size_bytes):
    row = conn.execute("""
        UPDATE campus_pages SET size_bytes = %s WHERE slug = %s RETURNING *
    """, (size_bytes, slug)).fetchone()
    if row is None:
        raise DomainError(404, "校园页面不存在")
    return row


def corpus(conn, suite_code):
    return conn.execute("""
        SELECT p.* FROM suite_corpus c JOIN campus_pages p ON p.slug = c.page_slug
        WHERE c.suite_code = %s ORDER BY p.slug
    """, (suite_code,)).fetchall()
