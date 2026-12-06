from secrets import token_hex

from core.errors import DomainError

from .offline import results
from .online_stats import statistics, winner

PUBLIC_FIELDS = "id, evaluation_id, label, min_per_arm, status, conclusion"


def get_experiment(conn, required, *, lock=False):
    statement = f"SELECT {PUBLIC_FIELDS}, traffic_salt FROM search_experiments WHERE id = %s"
    if lock:
        statement += " FOR UPDATE"
    row = conn.execute(statement, (required,)).fetchone()
    if row is None:
        raise DomainError(404, "分流实验不存在")
    return row


def list_experiments(conn):
    return conn.execute(f"SELECT {PUBLIC_FIELDS} FROM search_experiments ORDER BY id DESC LIMIT 100").fetchall()


def detail(conn, experiment_id):
    row = get_experiment(conn, experiment_id, lock=True)
    public = {key: value for key, value in row.items() if key != "traffic_salt"}
    return {**public, "arms": statistics(conn, experiment_id)}


def launch(conn, change):
    evaluated = results(conn, change.evaluation_id)
    scores = evaluated["means"]
    if evaluated["status"] != "scored" or scores["candidate"] <= scores["baseline"]:
        raise DomainError(409, "实验候选须已评测且平均 nDCG 高于现用配置")
    return conn.execute(f"""
        INSERT INTO search_experiments (evaluation_id, label, traffic_salt, min_per_arm)
        VALUES (%s, %s, %s, %s) RETURNING {PUBLIC_FIELDS}
    """, (change.evaluation_id, change.label, token_hex(16), change.min_per_arm)).fetchone()


def require_running(row):
    if row["status"] != "running":
        raise DomainError(409, "实验已结案，分流和点击数据均已封存")


def close(conn, experiment_id):
    row = get_experiment(conn, experiment_id, lock=True)
    require_running(row)
    arms = statistics(conn, experiment_id)
    if any(group["exposed"] < row["min_per_arm"] for group in arms.values()):
        raise DomainError(409, f"每组至少需要 {row['min_per_arm']} 位已曝光匿名访客")
    return conn.execute(f"""
        UPDATE search_experiments SET status = 'closed', conclusion = %s WHERE id = %s
        RETURNING {PUBLIC_FIELDS}
    """, (winner(arms), experiment_id)).fetchone()
