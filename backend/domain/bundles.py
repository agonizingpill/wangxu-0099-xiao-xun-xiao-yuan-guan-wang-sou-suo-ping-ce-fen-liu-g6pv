from core.errors import DomainError

from .catalog import corpus, get_profile
from .retrieval import normalize, ordered, tokens
from .suites import state


def _rows(conn, sql, params=()):
    return conn.execute(sql, params).fetchall()


def _load_suite(conn, suite_code):
    if state(conn, suite_code) != "frozen":
        raise DomainError(409, "标注集冻结后才能制作离线包")
    rows = _rows(conn, """
        SELECT q.id, q.query, q.inquiry_count, j.page_slug, j.relevance
        FROM suite_queries q JOIN page_judgments j ON j.query_id = q.id
        WHERE q.suite_code = %s ORDER BY q.id, j.page_slug
    """, (suite_code,))
    queries, by_id = [], {}
    for row in rows:
        item = by_id.get(row["id"])
        if item is None:
            item = {"id": row["id"], "query": row["query"],
                    "inquiries": row["inquiry_count"], "labels": {}}
            by_id[row["id"]] = item
            queries.append(item)
        item["labels"][row["page_slug"]] = row["relevance"]
    return queries


def _measure(selected, queries, page_index, profile):
    """Score a planned bundle by what its own pages can answer.

    ``covered`` counts queries that return any positively graded page.
    ``top1`` counts queries whose first hit is the best graded page for that query,
    i.e. the visitor lands on the intended entry without scanning further.
    """
    index = [page_index[slug] for slug in selected]
    covered_queries = top1_queries = covered_inquiries = top1_inquiries = 0
    for query in queries:
        labels = query["labels"]
        top_grade = max(labels.values(), default=0)
        ranked = ordered(query["query"], index, profile)
        if any(labels.get(slug, 0) > 0 for slug in ranked):
            covered_queries += 1
            covered_inquiries += query["inquiries"]
            if top_grade > 0 and labels.get(ranked[0], 0) == top_grade:
                top1_queries += 1
                top1_inquiries += query["inquiries"]
    return {
        "query_count": len(queries), "covered_queries": covered_queries,
        "top1_queries": top1_queries, "covered_inquiries": covered_inquiries,
        "top1_inquiries": top1_inquiries,
    }

def _improves(before, after):
    """Prefer more answerable queries, then more people reaching a relevant page first."""
    for field in ("covered_queries", "top1_inquiries", "covered_inquiries", "top1_queries"):
        if after[field] != before[field]:
            return after[field] > before[field]
    return False


def _key(measured, used, selected, order):
    """Metrics first; ties prefer fewer bytes, fewer pages, then earlier page order."""
    return (
        measured["covered_queries"], measured["top1_inquiries"], measured["covered_inquiries"],
        measured["top1_queries"], -used, -len(selected),
        tuple(-order[slug] for slug in sorted(selected)),
    )

def _choose_pages(queries, pages, profile, capacity):
    """Pick page copies to maximize questions answered, then people who first land right.

    One copy of a page serves every query that ranks it, so the search is over a set.
    Small corpora are solved exhaustively; large ones fall back to greedy additions.
    """
    page_index = {page["slug"]: page for page in pages}
    order = {page["slug"]: position for position, page in enumerate(pages)}
    candidates = sorted({
        slug for query in queries for slug, grade in query["labels"].items()
        if grade > 0 and slug in page_index
    })
    if len(candidates) <= 14:
        return _exhaustive(queries, page_index, profile, capacity, candidates, order)
    return _greedy(queries, page_index, profile, capacity, candidates)


def _exhaustive(queries, page_index, profile, capacity, candidates, order):
    """Branch and bound over answerable pages; coverage only grows when pages are added."""
    n = len(candidates)
    sizes = [page_index[slug]["size_bytes"] for slug in candidates]
    reachable = []
    for slug in candidates:
        covered = {
            q_pos for q_pos, query in enumerate(queries)
            if query["labels"].get(slug, 0) > 0
        }
        reachable.append(covered)
    suffix = [set() for _ in range(n + 1)]
    for index in range(n - 1, -1, -1):
        suffix[index] = suffix[index + 1] | reachable[index]

    # 用贪心解做下界，剪掉不可能更优的分支。
    greedy_selected, greedy_measured = _greedy(
        queries, page_index, profile, capacity, candidates
    )
    best = {**greedy_measured, "_selected": tuple(greedy_selected),
            "_used": sum(page_index[s]["size_bytes"] for s in greedy_selected)}
    best_key = _key(greedy_measured, best["_used"], greedy_selected, order)

    def walk(position, selected, used, covered_before):
        nonlocal best, best_key
        if len(covered_before | suffix[position]) < best["covered_queries"]:
            return
        if position == n:
            measured = _measure(selected, queries, page_index, profile)
            key = _key(measured, used, selected, order)
            if key > best_key:
                best, best_key = {**measured, "_selected": tuple(selected), "_used": used}, key
            return
        walk(position + 1, selected, used, covered_before)
        if used + sizes[position] <= capacity:
            walk(position + 1, selected + [candidates[position]], used + sizes[position],
                 covered_before | reachable[position])

    walk(0, [], 0, set())
    return list(best["_selected"]), {
        key: best[key] for key in ("query_count", "covered_queries", "top1_queries",
                                   "covered_inquiries", "top1_inquiries")
    }


def _greedy(queries, page_index, profile, capacity, candidates):
    """Greedy marginal gains, then a one-for-one swap pass to recover lost coverage."""
    selected, used = [], 0
    current = _measure(selected, queries, page_index, profile)
    while True:
        best = None
        for slug in candidates:
            if slug in selected:
                continue
            size = page_index[slug]["size_bytes"]
            if used + size > capacity:
                continue
            after = _measure(selected + [slug], queries, page_index, profile)
            if not _improves(current, after):
                continue
            key = (after["covered_queries"], after["top1_inquiries"],
                   after["covered_inquiries"], after["top1_queries"], -size, slug)
            if best is None or key > best[0]:
                best = (key, slug, size, after)
        if best is None:
            break
        _, slug, size, current = best
        selected.append(slug)
        used += size

    improved = True
    while improved:
        improved = False
        for slug in candidates:
            if slug in selected:
                continue
            size = page_index[slug]["size_bytes"]
            if used + size > capacity:
                continue
            after = _measure(selected + [slug], queries, page_index, profile)
            if _improves(current, after):
                selected.append(slug)
                used += size
                current = after
                improved = True
                break
    return selected, current


BUNDLE_FIELDS = """
    id, suite_code, profile, capacity_bytes, version, status, total_bytes, query_count,
    covered_queries, top1_queries, covered_inquiries, top1_inquiries,
    created_at, activated_at, retired_at
"""


def _bundle_pages(conn, bundle_id):
    return _rows(conn, """
        SELECT page_slug, size_bytes, title, summary, destination, position, installed_at
        FROM offline_bundle_pages WHERE bundle_id = %s ORDER BY position
    """, (bundle_id,))


def get_bundle(conn, bundle_id, *, lock=False):
    statement = f"SELECT {BUNDLE_FIELDS} FROM offline_bundles WHERE id = %s"
    if lock:
        statement += " FOR UPDATE"
    row = conn.execute(statement, (bundle_id,)).fetchone()
    if row is None:
        raise DomainError(404, "离线包不存在")
    return row


def detail(conn, bundle_id):
    return {**get_bundle(conn, bundle_id), "pages": _bundle_pages(conn, bundle_id)}


def active(conn, suite_code):
    """The complete version serving queries; an in-progress replacement stays invisible."""
    state(conn, suite_code)
    row = conn.execute(f"""
        SELECT {BUNDLE_FIELDS} FROM offline_bundles
        WHERE suite_code = %s AND status = 'ready'
    """, (suite_code,)).fetchone()
    if row is None:
        raise DomainError(404, "该标注集还没有装齐启用的离线包")
    return {**row, "pages": _bundle_pages(conn, row["id"])}


def listing(conn, suite_code):
    state(conn, suite_code)
    rows = _rows(conn, f"""
        SELECT {BUNDLE_FIELDS} FROM offline_bundles
        WHERE suite_code = %s ORDER BY version DESC
    """, (suite_code,))
    return [{**row, "pages": _bundle_pages(conn, row["id"])} for row in rows]


def every(conn):
    rows = _rows(conn, f"SELECT {BUNDLE_FIELDS} FROM offline_bundles ORDER BY id DESC LIMIT 200")
    return [{**row, "pages": _bundle_pages(conn, row["id"])} for row in rows]


def plan(conn, suite_code, profile_code, capacity):
    if state(conn, suite_code) != "frozen":
        raise DomainError(409, "标注集冻结后才能制作离线包")
    profile = get_profile(conn, profile_code)
    pages = corpus(conn, suite_code)
    queries = _load_suite(conn, suite_code)
    selected, measured = _choose_pages(queries, pages, profile, capacity)
    page_index = {page["slug"]: page for page in pages}
    return {
        "suite_code": suite_code, "profile": profile_code, "capacity_bytes": capacity,
        "used_bytes": sum(page_index[slug]["size_bytes"] for slug in selected),
        **measured,
        "pages": [
            {"page_slug": slug, "size_bytes": page_index[slug]["size_bytes"], "position": position}
            for position, slug in enumerate(selected, start=1)
        ],
    }


def create(conn, suite_code, change):
    if state(conn, suite_code, lock=True) != "frozen":
        raise DomainError(409, "标注集冻结后才能制作离线包")
    profile = get_profile(conn, change.profile)
    # 同一标注集的行锁保证版本号单调递增，并发建包不会撞号。
    version = conn.execute(
        "SELECT coalesce(max(version), 0) + 1 AS next FROM offline_bundles WHERE suite_code = %s",
        (suite_code,),
    ).fetchone()["next"]
    pages = corpus(conn, suite_code)
    queries = _load_suite(conn, suite_code)
    selected, measured = _choose_pages(queries, pages, profile, change.capacity_bytes)
    page_index = {page["slug"]: page for page in pages}
    total = sum(page_index[slug]["size_bytes"] for slug in selected)
    bundle = conn.execute(f"""
        INSERT INTO offline_bundles (
            suite_code, profile, title_weight, summary_weight, capacity_bytes, version,
            total_bytes, query_count, covered_queries, top1_queries, covered_inquiries, top1_inquiries
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING {BUNDLE_FIELDS}
    """, (
        suite_code, change.profile, profile["title_weight"], profile["summary_weight"],
        change.capacity_bytes, version, total, measured["query_count"], measured["covered_queries"],
        measured["top1_queries"], measured["covered_inquiries"], measured["top1_inquiries"],
    )).fetchone()
    if selected:
        with conn.cursor() as cursor:
            cursor.executemany("""
                INSERT INTO offline_bundle_pages (
                    bundle_id, page_slug, size_bytes, title, summary, destination, position
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, [
                (bundle["id"], slug, page_index[slug]["size_bytes"], page_index[slug]["title"],
                 page_index[slug]["summary"], page_index[slug]["destination"], position)
                for position, slug in enumerate(selected, start=1)
            ])
        _promote(conn, bundle["id"], final=False)
    else:
        # 容量为零或没有可覆盖的问法：空计划本身已完整，可以立即启用。
        _promote(conn, bundle["id"], final=True)
    return detail(conn, bundle["id"])


def install(conn, bundle_id, change):
    bundle = get_bundle(conn, bundle_id, lock=True)
    if bundle["status"] != "installing":
        raise DomainError(409, "只有安装中的离线包可以继续安装")
    pending = _rows(conn, """
        SELECT page_slug FROM offline_bundle_pages
        WHERE bundle_id = %s AND installed_at IS NULL ORDER BY position
    """, (bundle_id,))
    slugs = [row["page_slug"] for row in pending]
    if change.page_slugs is not None:
        plan = {row["page_slug"] for row in _bundle_pages(conn, bundle_id)}
        unknown = set(change.page_slugs) - plan
        if unknown:
            raise DomainError(422, "待装页面不在离线包计划中")
        wanted = set(change.page_slugs)
        slugs = [slug for slug in slugs if slug in wanted]
    if change.limit is not None:
        slugs = slugs[:change.limit]
    if slugs:
        conn.execute("""
            UPDATE offline_bundle_pages SET installed_at = now()
            WHERE bundle_id = %s AND page_slug = ANY(%s)
        """, (bundle_id, slugs))
    still_pending = conn.execute("""
        SELECT count(*) AS pending FROM offline_bundle_pages
        WHERE bundle_id = %s AND installed_at IS NULL
    """, (bundle_id,)).fetchone()["pending"]
    _promote(conn, bundle_id, final=still_pending == 0)
    return detail(conn, bundle_id)


def _promote(conn, bundle_id, *, final):
    """Only a fully installed replacement becomes ready; old versions stay retired-but-readable."""
    if not final:
        return
    row = get_bundle(conn, bundle_id, lock=True)
    if row["status"] != "installing":
        raise DomainError(409, "离线包已经启用或已退役")
    pending = conn.execute("""
        SELECT count(*) AS pending FROM offline_bundle_pages
        WHERE bundle_id = %s AND installed_at IS NULL
    """, (bundle_id,)).fetchone()["pending"]
    if pending:
        raise DomainError(409, "离线包还有页面没有装齐")
    conn.execute("""
        UPDATE offline_bundles SET status = 'retired', retired_at = now()
        WHERE suite_code = %s AND status = 'ready'
    """, (row["suite_code"],))
    conn.execute("""
        UPDATE offline_bundles SET status = 'ready', activated_at = now() WHERE id = %s
    """, (bundle_id,))


def search(conn, suite_code, text, limit):
    bundle = active(conn, suite_code)
    return _search(conn, bundle, text, limit)


def search_bundle(conn, bundle_id, text, limit):
    bundle = get_bundle(conn, bundle_id)
    if bundle["status"] == "installing":
        raise DomainError(409, "离线包尚未装齐启用，请查询当前可用版本")
    return _search(conn, bundle, text, limit)


def _search(conn, bundle, text, limit):
    query = normalize(text)
    if not tokens(query):
        raise DomainError(422, "查询至少需要一个有效词项")
    installed = _rows(conn, """
        SELECT page_slug, title, summary, destination, size_bytes FROM offline_bundle_pages
        WHERE bundle_id = %s AND installed_at IS NOT NULL ORDER BY position
    """, (bundle["id"],))
    index = [{"slug": row["page_slug"], "title": row["title"], "summary": row["summary"]}
             for row in installed]
    profile = conn.execute(
        "SELECT title_weight, summary_weight FROM offline_bundles WHERE id = %s", (bundle["id"],)
    ).fetchone()
    hits = ordered(query, index, profile)[:limit]
    by_slug = {row["page_slug"]: row for row in installed}
    return {
        "bundle_id": bundle["id"], "version": bundle["version"], "bundle_version": bundle["version"],
        "bundle_status": bundle["status"], "query": query, "hits": hits,
        "hit_pages": hits, "top_hit": hits[0] if hits else None,
        "pages": [
            {"page_slug": slug, "title": by_slug[slug]["title"],
             "destination": by_slug[slug]["destination"], "size_bytes": by_slug[slug]["size_bytes"]}
            for slug in hits
        ],
    }
