from math import log2
from statistics import fmean

ARMS = ("baseline", "candidate")


def dcg(grades):
    return sum((2 ** grade - 1) / log2(position + 2) for position, grade in enumerate(grades))


def ndcg(ranking, judgments, depth):
    ideal = dcg(sorted(judgments.values(), reverse=True)[:depth])
    if ideal == 0:
        return 0.0
    found = dcg([judgments.get(slug, 0) for slug in ranking[:depth]])
    return min(found / ideal, 1.0)


def means(per_query):
    if not per_query:
        return {}
    return {arm: fmean(row["ndcg"] for row in per_query if row["arm"] == arm) for arm in ARMS}
