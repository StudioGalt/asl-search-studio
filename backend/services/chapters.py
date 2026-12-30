from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

STOPWORDS = {
    "a", "about", "above", "after", "again", "all", "also", "am", "an", "and",
    "any", "are", "as", "at", "be", "because", "been", "before", "being", "but",
    "by", "can", "could", "did", "do", "does", "doing", "down", "during", "each",
    "everyone", "few", "for", "from", "further", "get", "go", "going", "got",
    "had", "has", "have", "having", "he", "hello", "her", "here", "hers", "hey",
    "hi", "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "just",
    "know", "let", "like", "make", "may", "me", "more", "most", "much", "must",
    "my", "need", "next", "no", "not", "now", "of", "off", "ok", "okay", "on",
    "once", "one", "only", "or", "other", "our", "out", "over", "own", "please",
    "really", "right", "said", "same", "say", "see", "she", "should", "so", "some",
    "still", "such", "sure", "take", "talk", "talking", "tell", "than", "thank",
    "thanks", "that", "the", "their", "them", "then", "there", "these", "they",
    "thing", "things", "think", "this", "those", "through", "to", "today", "too",
    "try", "two", "under", "up", "us", "use", "very", "want", "was", "way", "we",
    "welcome", "well", "were", "what", "when", "where", "which", "while", "who",
    "why", "will", "with", "would", "yeah", "yes", "you", "your", "yours",
    "percent", "yourself", "myself", "himself", "herself", "ourselves", "unable",
    "related", "possible", "quickly", "something", "anything", "someone", "anymore",
    "around", "away", "back", "come", "comes", "coming", "look", "looks", "looking",
    "start", "starts", "started", "first", "second", "third", "together",
}

_TOKEN_RE = re.compile(r"[a-zA-Z0-9']+")


def _get(item: Any, key: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def _content_tokens(text: str) -> list[str]:
    tokens = [t.strip("'").lower() for t in _TOKEN_RE.findall(text)]
    return [t for t in tokens if len(t) >= 3 and "'" not in t and t not in STOPWORDS]


def _cosine(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0
    common = set(a.keys()) & set(b.keys())
    dot = sum(a[k] * b[k] for k in common)
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


ACRONYMS = {"asl", "vri", "srt", "vtt", "irs", "cpa", "api", "faq", "hoh"}


def _format_word(word: str) -> str:
    return word.upper() if word.lower() in ACRONYMS else word.capitalize()


def _pick_chapter_title(texts: list[str], idf: dict[str, float], index: int) -> tuple[str, list[str]]:
    combined = " ".join(texts)
    tokens = _content_tokens(combined)
    if not tokens:
        return f"Part {index + 1}", []

    # Score unigrams and adjacent bigrams using corpus IDF + term frequency
    unigram_counts = Counter(tokens)
    bigram_counts: Counter[tuple[str, str]] = Counter()
    for i in range(len(tokens) - 1):
        if tokens[i] != tokens[i + 1]:
            bigram_counts[(tokens[i], tokens[i + 1])] += 1

    scored_phrases: list[tuple[float, str]] = []
    for (w1, w2), count in bigram_counts.items():
        # Prefer phrases containing repeated chapter concepts
        freq_boost = unigram_counts[w1] + unigram_counts[w2]
        score = (idf.get(w1, 1.0) + idf.get(w2, 1.0)) * (1.0 + 0.45 * freq_boost + 0.6 * count)
        scored_phrases.append((score, f"{w1} {w2}"))

    scored_words: list[tuple[float, str]] = []
    for word, count in unigram_counts.items():
        score = idf.get(word, 1.0) * (1.0 + 0.85 * count)
        scored_words.append((score, word))

    scored_phrases.sort(reverse=True)
    scored_words.sort(reverse=True)

    keywords = [w for _, w in scored_words[:5]]
    top_words = [_format_word(w) for w in keywords[:3]]

    if scored_phrases and scored_phrases[0][0] > (scored_words[0][0] * 1.6 if scored_words else 0):
        lead_phrase = " ".join(_format_word(w) for w in scored_phrases[0][1].split())
        extra = [w for w in top_words if w.lower() not in lead_phrase.lower()]
        title = f"{lead_phrase} & {extra[0]}" if extra else lead_phrase
    elif len(top_words) >= 2:
        title = f"{top_words[0]} & {top_words[1]}"
    elif top_words:
        title = top_words[0]
    else:
        title = f"Part {index + 1}"

    return title, keywords


def generate_chapters(segments: list[Any]) -> list[dict[str, Any]]:
    """Pure-Python topical chapter segmentation using lexical cohesion shifts."""
    if not segments:
        return []

    n = len(segments)
    if n <= 3:
        start = float(_get(segments[0], "start_time", 0.0))
        end = float(_get(segments[-1], "end_time", start))
        texts = [str(_get(s, "text", "")).strip() for s in segments]
        return [
            {
                "id": "ch_1",
                "title": "Overview",
                "start_time": start,
                "end_time": end,
                "summary": " ".join(texts[:2]).strip()[:180],
                "keywords": _content_tokens(" ".join(texts))[:5],
            }
        ]

    # Build document frequency across segments for IDF weighting
    seg_tokens = [_content_tokens(str(_get(s, "text", ""))) for s in segments]
    df: Counter[str] = Counter()
    for toks in seg_tokens:
        for t in set(toks):
            df[t] += 1
    idf = {t: math.log((n + 1) / (count + 1)) + 1.0 for t, count in df.items()}

    total_duration = max(
        1.0,
        float(_get(segments[-1], "end_time", 0.0)) - float(_get(segments[0], "start_time", 0.0)),
    )
    # Aim for ~3 to 6 chapters depending on length
    target_chapters = max(2, min(6, int(round(total_duration / 35.0)) or 2))
    target_chapters = min(target_chapters, max(2, n // 2))
    min_segs_per_chapter = max(2, n // (target_chapters + 2))

    # Compute boundary scores between consecutive windows (lower cosine = stronger topic shift)
    boundary_scores: list[tuple[float, int]] = []
    window = 2
    for i in range(min_segs_per_chapter, n - min_segs_per_chapter + 1):
        left_toks = [t for k in range(max(0, i - window), i) for t in seg_tokens[k]]
        right_toks = [t for k in range(i, min(n, i + window)) for t in seg_tokens[k]]
        sim = _cosine(Counter(left_toks), Counter(right_toks))

        # Slight bonus for noticeable signing pauses between segments
        gap = max(
            0.0,
            float(_get(segments[i], "start_time", 0.0))
            - float(_get(segments[i - 1], "end_time", 0.0)),
        )
        shift_score = (1.0 - sim) + min(0.35, gap * 0.12)
        boundary_scores.append((shift_score, i))

    boundary_scores.sort(key=lambda item: item[0], reverse=True)

    chosen_splits: list[int] = []
    for _, idx in boundary_scores:
        if len(chosen_splits) >= target_chapters - 1:
            break
        if all(abs(idx - existing) >= min_segs_per_chapter for existing in chosen_splits):
            chosen_splits.append(idx)

    chosen_splits.sort()
    ranges = []
    prev = 0
    for split in chosen_splits:
        ranges.append((prev, split))
        prev = split
    ranges.append((prev, n))

    chapters: list[dict[str, Any]] = []
    for ch_idx, (lo, hi) in enumerate(ranges):
        chunk = segments[lo:hi]
        texts = [str(_get(s, "text", "")).strip() for s in chunk if str(_get(s, "text", "")).strip()]
        start = float(_get(chunk[0], "start_time", 0.0))
        end = float(_get(chunk[-1], "end_time", start))
        title, keywords = _pick_chapter_title(texts, idf, ch_idx)
        summary = " ".join(texts[:2]).strip()
        if len(summary) > 190:
            summary = summary[:187].rstrip() + "..."
        chapters.append(
            {
                "id": f"ch_{ch_idx + 1}",
                "title": title,
                "start_time": round(start, 2),
                "end_time": round(end, 2),
                "summary": summary,
                "keywords": keywords,
            }
        )

    return chapters
