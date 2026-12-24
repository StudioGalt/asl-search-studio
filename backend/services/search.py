from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

# Pure-Python semantic expansion groups tailored to common ASL-to-English phrasing variations.
# Example: signing "leave your car" matches "parking"; "when taxes are due" matches "tax deadline".
SYNONYM_GROUPS: list[set[str]] = [
    {"park", "parking", "car", "vehicle", "garage", "lot", "drive"},
    {"register", "registration", "signup", "enroll", "enrollment", "apply", "application", "form"},
    {"deadline", "due", "cutoff", "last", "final", "date", "schedule", "calendar", "time"},
    {"tax", "taxes", "irs", "filing", "refund", "deduction", "w2", "1099", "income"},
    {"interpreter", "interpreting", "vri", "caption", "captions", "subtitle", "subtitles", "access", "accessibility"},
    {"emergency", "urgent", "hospital", "clinic", "doctor", "nurse", "medical", "health", "medicine", "pharmacy"},
    {"money", "cost", "price", "fee", "free", "pay", "payment", "budget", "grant", "scholarship", "fund"},
    {"school", "class", "course", "lecture", "teacher", "professor", "student", "homework", "exam", "degree"},
    {"work", "job", "career", "interview", "resume", "hire", "employer", "office", "meeting"},
    {"home", "house", "apartment", "rent", "lease", "landlord", "mortgage", "buy", "purchase"},
    {"community", "event", "townhall", "meeting", "workshop", "conference", "volunteer", "group"},
    {"video", "camera", "lighting", "frame", "framing", "background", "record", "recording", "filming", "upload"},
    {"asl", "sign", "signing", "deaf", "hoh", "facial", "expression", "grammar", "fingerspell", "classifiers"},
    {"help", "support", "question", "contact", "email", "message", "assistance"},
    {"food", "eat", "lunch", "dinner", "breakfast", "restaurant", "menu", "order"},
    {"travel", "flight", "airport", "gate", "bus", "train", "transit", "ticket", "delay"},
]

_SYNONYM_MAP: dict[str, set[str]] = {}
for _group in SYNONYM_GROUPS:
    for _word in _group:
        _SYNONYM_MAP.setdefault(_word, set()).update(_group - {_word})

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "to", "of",
    "in", "on", "at", "for", "with", "about", "into", "by", "from", "and",
    "or", "but", "so", "if", "that", "this", "it", "as", "do", "does", "did",
    "i", "you", "we", "they", "he", "she", "my", "your", "our", "their",
}

_TOKEN_RE = re.compile(r"[a-zA-Z0-9']+")


def _get(item: Any, key: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def light_stem(word: str) -> str:
    w = word.lower().strip("'")
    if len(w) <= 3:
        return w
    for suffix, min_len in (
        ("ingly", 6),
        ("edly", 5),
        ("tion", 6),
        ("ment", 6),
        ("ness", 6),
        ("ing", 5),
        ("ies", 4),
        ("ied", 4),
        ("ers", 5),
        ("ed", 4),
        ("es", 4),
        ("ly", 5),
        ("s", 4),
    ):
        if w.endswith(suffix) and len(w) >= min_len:
            if suffix in ("ies", "ied"):
                return w[:-3] + "y"
            if suffix == "tion":
                return w[:-4] + "t"
            return w[: -len(suffix)]
    return w


def tokenize(text: str) -> list[str]:
    raw = [t.strip("'").lower() for t in _TOKEN_RE.findall(text)]
    return [t for t in raw if len(t) >= 2 and t not in _STOPWORDS]


def char_ngrams(text: str, n: int = 3) -> Counter[str]:
    cleaned = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) < n:
        return Counter([cleaned]) if cleaned else Counter()
    return Counter(cleaned[i : i + n] for i in range(len(cleaned) - n + 1))


def _weighted_term_vector(text: str, expand_synonyms: bool = True) -> dict[str, float]:
    vec: dict[str, float] = {}
    tokens = tokenize(text)
    for tok in tokens:
        stem = light_stem(tok)
        vec[tok] = vec.get(tok, 0.0) + 1.0
        if stem != tok:
            vec[stem] = vec.get(stem, 0.0) + 0.85
        if expand_synonyms:
            related = _SYNONYM_MAP.get(tok) or _SYNONYM_MAP.get(stem)
            if related:
                for syn in related:
                    syn_stem = light_stem(syn)
                    vec[syn] = max(vec.get(syn, 0.0), 0.45)
                    vec[syn_stem] = max(vec.get(syn_stem, 0.0), 0.40)
    return vec


def _cosine_dict(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    common = set(a.keys()) & set(b.keys())
    if not common:
        return 0.0
    dot = sum(a[k] * b[k] for k in common)
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _find_chapter_title(chapters: list[Any], start_time: float) -> str | None:
    for ch in chapters:
        ch_start = float(_get(ch, "start_time", 0.0))
        ch_end = float(_get(ch, "end_time", 0.0))
        if ch_start - 0.01 <= start_time <= ch_end + 0.01:
            return str(_get(ch, "title", ""))
    return None


def search_library(
    videos: list[Any],
    query: str,
    video_id: str | None = None,
    limit: int = 25,
) -> list[dict[str, Any]]:
    """
    Pure-Python hybrid search across all indexed ASL videos (or one video):
    combines exact phrase match + stemmed IDF overlap + synonym semantic expansion + char 3-gram similarity.
    """
    clean_query = query.strip()
    if not clean_query:
        return []

    filtered_videos = [
        v
        for v in videos
        if _get(v, "status") == "completed"
        and (video_id is None or _get(v, "id") == video_id)
    ]

    # Collect corpus segments for IDF weighting
    docs: list[tuple[Any, Any, str, str | None]] = []
    df: Counter[str] = Counter()
    for video in filtered_videos:
        chapters = list(_get(video, "chapters", []) or [])
        title_str = str(_get(video, "title", ""))
        tags_str = " ".join(_get(video, "tags", []) or [])
        for seg in _get(video, "segments", []) or []:
            seg_text = str(_get(seg, "text", ""))
            ch_title = _find_chapter_title(chapters, float(_get(seg, "start_time", 0.0)))
            context = f"{seg_text} {ch_title or ''} {title_str} {tags_str}"
            docs.append((video, seg, context, ch_title))
            stems = {light_stem(t) for t in tokenize(seg_text)}
            for s in stems:
                df[s] += 1

    if not docs:
        return []

    num_docs = len(docs)
    idf = {term: math.log((num_docs + 1) / (count + 1)) + 1.0 for term, count in df.items()}

    q_lower = clean_query.lower()
    q_tokens = tokenize(clean_query)
    q_stems = {light_stem(t) for t in q_tokens}
    q_vec = _weighted_term_vector(clean_query, expand_synonyms=True)
    # Apply IDF weighting to query vector
    for term in list(q_vec.keys()):
        q_vec[term] *= idf.get(light_stem(term), 1.1)
    q_ngrams = char_ngrams(clean_query, 3)

    hits: list[dict[str, Any]] = []
    for video, seg, context, ch_title in docs:
        seg_text = str(_get(seg, "text", ""))
        seg_lower = seg_text.lower()
        seg_tokens = tokenize(seg_text)
        seg_stems = {light_stem(t) for t in seg_tokens}

        # 1. Exact substring phrase match bonus
        exact_phrase = 1.0 if q_lower in seg_lower else 0.0

        # 2. Direct & stemmed token matches
        matched_terms: list[str] = []
        for qt in q_tokens:
            qs = light_stem(qt)
            if qt in seg_lower or qs in seg_stems:
                matched_terms.append(qt)
            else:
                syns = _SYNONYM_MAP.get(qt) or _SYNONYM_MAP.get(qs) or set()
                for st in seg_tokens:
                    if st in syns or light_stem(st) in syns:
                        matched_terms.append(st)
                        break

        # 3. Weighted semantic + lexical cosine similarity on segment text
        seg_vec = _weighted_term_vector(seg_text, expand_synonyms=True)
        for term in list(seg_vec.keys()):
            seg_vec[term] *= idf.get(light_stem(term), 1.0)
        sem_sim = _cosine_dict(q_vec, seg_vec)

        # 4. Context boost (chapter + video title + tags)
        ctx_vec = _weighted_term_vector(context, expand_synonyms=False)
        ctx_sim = _cosine_dict(q_vec, ctx_vec)

        # 5. Fuzzy character 3-gram similarity (helps with typos / morphology)
        seg_ngrams = char_ngrams(seg_text, 3)
        ngram_sim = _cosine_dict(
            {k: float(v) for k, v in q_ngrams.items()},
            {k: float(v) for k, v in seg_ngrams.items()},
        )

        token_coverage = (len(set(matched_terms)) / len(q_tokens)) if q_tokens else 0.0
        score = (
            exact_phrase * 0.55
            + token_coverage * 0.40
            + sem_sim * 0.50
            + ctx_sim * 0.12
            + ngram_sim * 0.15
        )

        if score < 0.14 and exact_phrase == 0.0:
            continue

        hits.append(
            {
                "video_id": str(_get(video, "id")),
                "video_title": str(_get(video, "title", "")),
                "signer": str(_get(video, "signer", "")),
                "thumbnail_url": _get(video, "thumbnail_url"),
                "segment_id": str(_get(seg, "id")),
                "start_time": float(_get(seg, "start_time", 0.0)),
                "end_time": float(_get(seg, "end_time", 0.0)),
                "text": seg_text,
                "confidence": float(_get(seg, "confidence", 0.9)),
                "chapter_title": ch_title,
                "score": round(min(1.0, score), 4),
                "matched_terms": sorted(set(matched_terms)),
            }
        )

    hits.sort(key=lambda h: (h["score"], h["confidence"]), reverse=True)
    return hits[:limit]
