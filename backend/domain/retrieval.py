import re
import unicodedata
from functools import lru_cache


def normalize(query):
    return " ".join(unicodedata.normalize("NFKC", query).casefold().split())


@lru_cache(maxsize=4096)
def tokens(value):
    return frozenset(re.findall(r"[^\W_]+", normalize(value), flags=re.UNICODE))


def ordered(query, index, profile):
    """Rank pages by term overlap; ties fall back to ascending page slug."""
    terms = tokens(query)
    ranked = []
    for page in index:
        title_overlap = len(terms & tokens(page["title"]))
        summary_overlap = len(terms & tokens(page["summary"]))
        score = title_overlap * profile["title_weight"] + summary_overlap * profile["summary_weight"]
        if score > 0:
            ranked.append((score, page["slug"]))
    return [slug for _, slug in sorted(ranked, key=lambda row: (-row[0], row[1]))]


def retrieve(query, index, profile, depth):
    return ordered(query, index, profile)[:depth]
