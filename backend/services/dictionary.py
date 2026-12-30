from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from config import DATA_DIR
from services.search import _SYNONYM_MAP, light_stem, search_library, tokenize

ASL_LEX_PATH = DATA_DIR / "asl_lex_compact.json"
CUSTOM_OCR_DICT_PATH = DATA_DIR / "custom_dictionary.txt"

_NON_WORD_RE = re.compile(r"[^a-z0-9 ]+")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", _NON_WORD_RE.sub(" ", text.lower())).strip()


def _pretty_label(raw: str) -> str:
    if not raw:
        return ""
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", raw)
    return spaced.replace("_", " ").strip()


class ASLLexDictionary:
    """
    Pure-Python closest-word matcher powered by ASL-LEX 2.0 (CC BY 4.0, 2,722 ASL signs)
    plus an optional local custom OCR word list (backend/data/custom_dictionary.txt).
    """

    def __init__(self) -> None:
        self.source: str = "ASL-LEX 2.0 (Caselli, Sehyr, Cohen-Goldberg, & Emmorey)"
        self.license: str = "CC BY 4.0"
        self.url: str = "https://asl-lex.org/"
        self._entries: list[dict[str, Any]] = []
        self._loaded: bool = False

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        entries: list[dict[str, Any]] = []

        if ASL_LEX_PATH.exists():
            try:
                raw = json.loads(ASL_LEX_PATH.read_text(encoding="utf-8"))
                self.source = raw.get("source", self.source)
                self.license = raw.get("license", self.license)
                self.url = raw.get("url", self.url)
                for item in raw.get("entries", []):
                    word = str(item.get("word") or item.get("entry_id") or "").strip()
                    if not word:
                        continue
                    aliases = [str(a).strip() for a in item.get("aliases", []) if str(a).strip()]
                    norm_terms = [_norm(word)] + [_norm(a) for a in aliases]
                    norm_terms = [t for t in dict.fromkeys(norm_terms) if t]
                    stems = {light_stem(tok) for term in norm_terms for tok in tokenize(term)}
                    entries.append(
                        {
                            "entry_id": str(item.get("entry_id", word)),
                            "lemma_id": str(item.get("lemma_id", word)),
                            "word": word,
                            "aliases": aliases,
                            "norm_terms": norm_terms,
                            "stems": stems,
                            "handshape": _pretty_label(str(item.get("handshape", ""))),
                            "non_dominant_handshape": _pretty_label(
                                str(item.get("non_dominant_handshape", ""))
                            ),
                            "location": _pretty_label(str(item.get("location", ""))),
                            "movement": _pretty_label(str(item.get("movement", ""))),
                            "sign_type": _pretty_label(str(item.get("sign_type", ""))),
                            "lexical_class": _pretty_label(str(item.get("lexical_class", ""))),
                            "frequency": float(item.get("frequency", 0.0) or 0.0),
                            "source": "ASL-LEX 2.0",
                        }
                    )
            except Exception:
                pass

        # Optional user-supplied OCR word list (one word/gloss per line)
        if CUSTOM_OCR_DICT_PATH.exists():
            try:
                seen = {e["word"].lower() for e in entries}
                for line in CUSTOM_OCR_DICT_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
                    w = line.strip()
                    if not w or w.startswith("#") or w.lower() in seen:
                        continue
                    seen.add(w.lower())
                    nw = _norm(w)
                    if not nw:
                        continue
                    entries.append(
                        {
                            "entry_id": nw.replace(" ", "_"),
                            "lemma_id": nw.replace(" ", "_"),
                            "word": w,
                            "aliases": [],
                            "norm_terms": [nw],
                            "stems": {light_stem(tok) for tok in tokenize(nw)},
                            "handshape": "",
                            "non_dominant_handshape": "",
                            "location": "",
                            "movement": "",
                            "sign_type": "",
                            "lexical_class": "",
                            "frequency": 0.0,
                            "source": "Custom OCR List",
                        }
                    )
            except Exception:
                pass

        self._entries = entries

    def status(self) -> dict[str, Any]:
        self._ensure_loaded()
        return {
            "loaded": bool(self._entries),
            "count": len(self._entries),
            "source": self.source,
            "license": self.license,
            "url": self.url,
            "custom_ocr_loaded": CUSTOM_OCR_DICT_PATH.exists(),
        }

    def find_closest(
        self,
        query: str,
        videos: list[Any] | None = None,
        video_id: str | None = None,
        limit: int = 6,
    ) -> list[dict[str, Any]]:
        """
        Finds the closest ASL-LEX dictionary sign(s) to a query (handles typos,
        OCR noise, inflections like 'Families.' -> 'family', synonyms like 'vehicle' -> 'car',
        and multi-word phrases).
        """
        self._ensure_loaded()
        q_norm = _norm(query)
        if not q_norm or not self._entries:
            return []

        q_tokens = tokenize(q_norm) or [q_norm]
        q_stems = {light_stem(t) for t in q_tokens}
        q_synonyms: set[str] = set()
        for tok in q_tokens:
            stem = light_stem(tok)
            q_synonyms.update(_SYNONYM_MAP.get(tok, set()))
            q_synonyms.update(_SYNONYM_MAP.get(stem, set()))
        q_syn_stems = {light_stem(s) for s in q_synonyms}

        scored: list[tuple[float, dict[str, Any]]] = []
        for entry in self._entries:
            best = 0.0

            for term in entry["norm_terms"]:
                # 1. Exact full match
                if term == q_norm:
                    best = max(best, 1.0)
                    continue

                # 2. Exact match on one of the query's content words (e.g. "I love my family" -> "family")
                if term in q_tokens:
                    best = max(best, 0.96)
                    continue

                # 3. Stemmed match (e.g. "Families." -> "family")
                term_stem = light_stem(term)
                if term_stem in q_stems and len(term) >= 3:
                    best = max(best, 0.93)
                    continue

                # 4. Prefix match (e.g. "anymor" -> "anymore")
                if len(q_norm) >= 3 and term.startswith(q_norm):
                    ratio = 0.84 + 0.12 * (len(q_norm) / max(len(term), 1))
                    best = max(best, min(0.95, ratio))

                # 5. Fuzzy edit similarity (catches typos & OCR errors like "veicle", "familys", "flod")
                full_ratio = SequenceMatcher(None, q_norm, term).ratio()
                if full_ratio >= 0.66:
                    best = max(best, full_ratio * 0.92)

                for qt in q_tokens:
                    if len(qt) < 3:
                        continue
                    if term.startswith(qt) and len(qt) >= 4:
                        best = max(best, 0.82)
                    tok_ratio = SequenceMatcher(None, qt, term).ratio()
                    if tok_ratio >= 0.72:
                        best = max(best, tok_ratio * 0.88)

            # 6. Semantic synonym match (e.g. "vehicle" -> "car", "drive")
            if best < 0.80 and entry["stems"]:
                if entry["stems"] & q_syn_stems:
                    best = max(best, 0.80)

            if best < 0.62:
                continue

            # Tiny frequency tie-breaker so common ASL-LEX variants rank cleanly first
            rank_score = best + min(0.03, entry["frequency"] * 0.004)
            scored.append((rank_score, {**entry, "_sim": round(min(1.0, best), 4)}))

        scored.sort(key=lambda item: item[0], reverse=True)

        # Deduplicate by display word (keep highest-ranked ASL-LEX variant per word)
        results: list[dict[str, Any]] = []
        seen_words: set[str] = set()
        for _, entry in scored:
            key = entry["word"].lower()
            if key in seen_words:
                continue
            seen_words.add(key)

            lib_hits = 0
            if videos:
                lib_hits = len(
                    search_library(videos, query=entry["word"], video_id=video_id, limit=20)
                )

            results.append(
                {
                    "entry_id": entry["entry_id"],
                    "lemma_id": entry["lemma_id"],
                    "word": entry["word"],
                    "similarity": entry["_sim"],
                    "handshape": entry["handshape"],
                    "non_dominant_handshape": entry["non_dominant_handshape"],
                    "location": entry["location"],
                    "movement": entry["movement"],
                    "sign_type": entry["sign_type"],
                    "lexical_class": entry["lexical_class"],
                    "source": entry["source"],
                    "library_hits": lib_hits,
                }
            )
            if len(results) >= limit:
                break

        # If any candidates exist in our indexed library, float exact/high-match library hits cleanly
        results.sort(
            key=lambda r: (
                r["similarity"] >= 0.90,
                r["library_hits"] > 0,
                r["similarity"],
                r["library_hits"],
            ),
            reverse=True,
        )
        return results


asl_lex = ASLLexDictionary()
