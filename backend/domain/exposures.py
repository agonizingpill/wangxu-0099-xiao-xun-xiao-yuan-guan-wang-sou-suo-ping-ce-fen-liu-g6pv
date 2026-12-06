from core.errors import DomainError

from .assignment import arm_for
from .catalog import corpus, get_profile
from .experiments import get_experiment, require_running
from .offline import get_evaluation
from .retrieval import normalize, retrieve, tokens


def assignment(conn, experiment_id, visitor):
    experiment = get_experiment(conn, experiment_id)
    return {"experiment_id": experiment_id, "visitor": visitor, "arm": arm_for(experiment["traffic_salt"], visitor)}


def serve(conn, experiment_id, change):
    experiment = get_experiment(conn, experiment_id, lock=True)
    require_running(experiment)
    query = normalize(change.query)
    if not tokens(query):
        raise DomainError(422, "查询至少需要一个有效词项")
    previous = conn.execute("""
        SELECT * FROM search_exposures WHERE experiment_id = %s AND visitor = %s
    """, (experiment_id, change.visitor)).fetchone()
    if previous is not None:
        if previous["query"] != query:
            raise DomainError(409, "该访客已记录另一条试验查询")
        return previous
    arm = arm_for(experiment["traffic_salt"], change.visitor)
    evaluation = get_evaluation(conn, experiment["evaluation_id"])
    profile = get_profile(conn, evaluation[arm])
    pages = corpus(conn, evaluation["suite_code"])
    ranking = retrieve(query, pages, profile, evaluation["depth"])
    return conn.execute("""
        INSERT INTO search_exposures (experiment_id, visitor, arm, query, ranking)
        VALUES (%s, %s, %s, %s, %s) RETURNING *
    """, (experiment_id, change.visitor, arm, query, ranking)).fetchone()


def convert(conn, experiment_id, change):
    experiment = get_experiment(conn, experiment_id, lock=True)
    require_running(experiment)
    exposure = conn.execute("""
        SELECT ranking FROM search_exposures WHERE id = %s AND experiment_id = %s
    """, (change.exposure_id, experiment_id)).fetchone()
    if exposure is None:
        raise DomainError(404, "该曝光不属于当前实验")
    if change.page_slug not in exposure["ranking"]:
        raise DomainError(409, "点击页面没有出现在该访客的展示结果中")
    previous = conn.execute("""
        SELECT * FROM destination_clicks WHERE exposure_id = %s
    """, (change.exposure_id,)).fetchone()
    if previous is not None:
        if previous["page_slug"] != change.page_slug:
            raise DomainError(409, "该访客已归因到另一个点击页面")
        return previous
    return conn.execute("""
        INSERT INTO destination_clicks (exposure_id, page_slug) VALUES (%s, %s) RETURNING *
    """, (change.exposure_id, change.page_slug)).fetchone()
