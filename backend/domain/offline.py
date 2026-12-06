from collections import defaultdict

from core.errors import DomainError
from core.jobs import enqueue

from .catalog import corpus, get_profile
from .metrics import means, ndcg
from .retrieval import retrieve
from .suites import state


def get_evaluation(conn, row_id, *, lock=False):
    statement = "SELECT * FROM offline_evaluations WHERE id = %s"
    if lock:
        statement += " FOR UPDATE"
    result = conn.execute(statement, (row_id,)).fetchone()
    if result is None:
        raise DomainError(404, "未找到离线评测")
    return result


def results(conn, row_id):
    run = get_evaluation(conn, row_id)
    per_query = conn.execute("""
        SELECT q.query, s.arm, s.ranking, s.ndcg
        FROM query_scores s JOIN suite_queries q ON q.id = s.query_id
        WHERE s.evaluation_id = %s ORDER BY q.query, s.arm
    """, (row_id,)).fetchall()
    return {**run, "per_query": per_query, "means": means(per_query)}


def queue(conn, change):
    if state(conn, change.suite_code) != "frozen":
        raise DomainError(409, "标注集冻结后才能提交离线评测")
    get_profile(conn, change.baseline)
    get_profile(conn, change.candidate)
    row = conn.execute("""
        INSERT INTO offline_evaluations (suite_code, baseline, candidate, depth)
        VALUES (%(suite_code)s, %(baseline)s, %(candidate)s, %(depth)s) RETURNING id
    """, change.model_dump()).fetchone()
    job = enqueue(conn, "campus_offline_relevance", {"evaluation_id": row["id"]})
    conn.execute("UPDATE offline_evaluations SET job_id = %s WHERE id = %s", (job["id"], row["id"]))
    return {"evaluation_id": row["id"], "job": job}


def calculate(conn, row_id):
    evaluation = get_evaluation(conn, row_id, lock=True)
    if evaluation["status"] != "queued":
        raise DomainError(409, "离线评测已经计算")
    rows = conn.execute("""
        SELECT q.id, q.query, j.page_slug, j.relevance
        FROM suite_queries q JOIN page_judgments j ON j.query_id = q.id
        WHERE q.suite_code = %s ORDER BY q.id, j.page_slug
    """, (evaluation["suite_code"],)).fetchall()
    queries = defaultdict(dict)
    for row in rows:
        queries[row["id"], row["query"]][row["page_slug"]] = row["relevance"]
    pages = corpus(conn, evaluation["suite_code"])
    depth = evaluation["depth"]
    scores = []
    for arm in ("baseline", "candidate"):
        profile = get_profile(conn, evaluation[arm])
        for (query_id, query), labels in queries.items():
            ranked = retrieve(query, pages, profile, depth)
            scores.append((row_id, query_id, arm, ranked, ndcg(ranked, labels, depth)))
    with conn.cursor() as cursor:
        cursor.executemany("""
            INSERT INTO query_scores (evaluation_id, query_id, arm, ranking, ndcg)
            VALUES (%s, %s, %s, %s, %s)
        """, scores)
    conn.execute("UPDATE offline_evaluations SET status = 'scored' WHERE id = %s", (row_id,))
    return {"evaluation_id": row_id, "means": means([{"arm": row[2], "ndcg": row[4]} for row in scores])}
