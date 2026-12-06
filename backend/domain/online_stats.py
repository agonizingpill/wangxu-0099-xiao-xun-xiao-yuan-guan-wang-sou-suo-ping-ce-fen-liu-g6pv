from math import sqrt

from .metrics import ARMS


def interval(converted, samples):
    if samples == 0:
        return [0.0, 1.0]
    z = 1.959963984540054
    rate = converted / samples
    scale = 1 + z * z / samples
    center = (rate + z * z / (2 * samples)) / scale
    radius = z * sqrt(rate * (1 - rate) / samples + z * z / (4 * samples ** 2)) / scale
    return [max(0.0, center - radius), min(1.0, center + radius)]


def statistics(conn, experiment_id):
    observed = conn.execute("""
        SELECT e.arm, count(*) AS exposed, count(c.exposure_id) AS converted
        FROM search_exposures e LEFT JOIN destination_clicks c ON c.exposure_id = e.id
        WHERE e.experiment_id = %s GROUP BY e.arm
    """, (experiment_id,)).fetchall()
    by_arm = {row["arm"]: row for row in observed}
    return {
        arm: {
            "exposed": observed["exposed"], "converted": observed["converted"],
            "rate": observed["converted"] / observed["exposed"] if observed["exposed"] else None,
            "wilson_95": interval(observed["converted"], observed["exposed"]),
        }
        for arm in ARMS
        for observed in [by_arm.get(arm, {"exposed": 0, "converted": 0})]
    }


def winner(arms):
    base, candidate = arms["baseline"]["wilson_95"], arms["candidate"]["wilson_95"]
    if candidate[0] > base[1]:
        return "candidate"
    if base[0] > candidate[1]:
        return "baseline"
    return "inconclusive"
