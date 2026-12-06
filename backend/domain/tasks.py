from core.errors import DomainError

from .offline import calculate


def run(conn, kind, payload):
    if kind != "campus_offline_relevance":
        raise DomainError(422, "未知校园检索评测任务")
    return calculate(conn, payload["evaluation_id"])
