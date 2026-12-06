import re
import unicodedata


def normalize(query):
    return " ".join(unicodedata.normalize("NFKC", query).casefold().split())


def tokens(value):
    return set(re.findall(r"[^\W_]+", normalize(value), flags=re.UNICODE))


def retrieve(query, index, profile, depth):
    terms = tokens(query)
    ranked = []
    for page in index:
        title_overlap = len(terms & tokens(page["title"]))
        summary_overlap = len(terms & tokens(page["summary"]))
        score = title_overlap * profile["title_weight"] + summary_overlap * profile["summary_weight"]
        if score > 0:
            ranked.append((score, page["slug"]))
    return [slug for _, slug in sorted(ranked, key=lambda row: (-row[0], row[1]))[:depth]]
