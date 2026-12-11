from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.decomposition import TruncatedSVD

from .parse import Passage

TOKEN_RE = re.compile(r"[a-z0-9]+(?:[%][a-z0-9]*)?")
KEEP = {"due", "first", "last", "after", "before", "per", "late", "off", "without"}
STOP = (set(ENGLISH_STOP_WORDS) - KEEP) | {"course", "class", "syllabus", "s", "does", "doe", "need", "know"}


def stem(w: str) -> str:
    for suf, rep in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)] + rep
    return w


def tokenize(text: str) -> list[str]:
    return [stem(t) for t in TOKEN_RE.findall(text.lower()) if t not in STOP]


SYNONYMS = {
    "late": ["penalty", "deduction", "extension", "grace", "deadline"],
    "penalty": ["deduction", "late", "lose", "points"],
    "extension": ["late", "deadline", "grace"],
    "worth": ["weight", "percent", "grade", "count"],
    "weight": ["worth", "percent", "grade"],
    "percent": ["weight", "worth"],
    "office": ["student", "hours"],
    "hours": ["office", "student"],
    "ta": ["assistant", "teaching"],
    "drop": ["withdraw", "transcript"],
    "withdraw": ["drop"],
    "due": ["deadline", "submit"],
    "deadline": ["due"],
    "exam": ["test", "final", "midterm"],
    "midterm": ["exam", "test"],
    "test": ["exam", "quiz"],
    "quiz": ["quizzes", "test"],
    "absence": ["attendance", "miss"],
    "attendance": ["absence", "miss"],
    "cheat": ["integrity", "collaboration", "plagiarism"],
    "collaborate": ["collaboration", "discuss", "share"],
    "professor": ["instructor"],
    "instructor": ["professor"],
}
_SYN_STEMMED = {stem(k): [stem(v) for v in vs] for k, vs in SYNONYMS.items()}
for _k, _vs in list(_SYN_STEMMED.items()):
    for _v in _vs:
        _SYN_STEMMED.setdefault(_v, [])
        if _k not in _SYN_STEMMED[_v]:
            _SYN_STEMMED[_v].append(_k)


def expand_tokens(tokens: list[str]) -> list[str]:
    extra = []
    for t in tokens:
        for v in _SYN_STEMMED.get(t, []):
            if v not in tokens and v not in extra:
                extra.append(v)
    return tokens + extra


COURSE_RE = re.compile(r"\b([A-Za-z]{2,5})\s?(\d{3}[A-Za-z]?)\b")


def norm_course(c: str) -> str:
    return re.sub(r"\s+", "", c).upper()


@dataclass
class Hit:
    passage: Passage
    score: float
    rank: int
    method: str


class SemanticEncoder:

    def __init__(self, model_name: str = "all-MiniLM-L6-v2", force_lsa: bool = False):
        self.kind = "lsa"
        self.model = None
        if not force_lsa:
            try:
                from sentence_transformers import SentenceTransformer
                self.model = SentenceTransformer(model_name)
                self.kind = f"sbert:{model_name}"
            except Exception:
                self.model = None

    def fit(self, texts: list[str]):
        if self.model is not None:
            self.doc_vecs = self._norm(self.model.encode(texts, batch_size=32, show_progress_bar=False))
        else:
            self.tfidf = TfidfVectorizer(tokenizer=tokenize, lowercase=False, token_pattern=None,
                                         ngram_range=(1, 2), sublinear_tf=True, min_df=1)
            X = self.tfidf.fit_transform(texts)
            k = max(2, min(100, X.shape[0] - 1, X.shape[1] - 1))
            self.svd = TruncatedSVD(n_components=k, random_state=0)
            self.doc_vecs = self._norm(self.svd.fit_transform(X))
        return self

    def encode_query(self, q: str) -> np.ndarray:
        if self.model is not None:
            return self._norm(self.model.encode([q], show_progress_bar=False))[0]
        return self._norm(self.svd.transform(self.tfidf.transform([q])))[0]

    @staticmethod
    def _norm(M):
        M = np.asarray(M, dtype=np.float32)
        n = np.linalg.norm(M, axis=1, keepdims=True)
        n[n == 0] = 1
        return M / n


class SearchEngine:
    METHODS = ("keyword", "bm25", "semantic", "hybrid")

    def __init__(self, passages: list[Passage], force_lsa: bool = False, rrf_k: int = 60,
                 expand: bool = True):
        self.passages = passages
        self.rrf_k = rrf_k
        self.expand = expand
        self.courses = sorted({p.course for p in passages})
        self._index = {p.pid: i for i, p in enumerate(passages)}
        texts = [p.full_text for p in passages]
        self.tokens = [tokenize(t) for t in texts]
        self.bm25 = BM25Okapi(self.tokens, k1=1.2, b=0.75)
        self.encoder = SemanticEncoder(force_lsa=force_lsa).fit(texts)

    def _mask(self, courses):
        if not courses:
            return np.ones(len(self.passages), bool)
        cs = set(courses)
        return np.array([p.course in cs for p in self.passages])

    def keyword_scores(self, query: str) -> np.ndarray:
        terms = [t for t in TOKEN_RE.findall(query.lower()) if t not in STOP]
        scores = np.zeros(len(self.passages))
        for i, p in enumerate(self.passages):
            low = p.full_text.lower()
            scores[i] = sum(1 for t in set(terms) if re.search(rf"\b{re.escape(t)}\b", low))
        return scores

    def bm25_scores(self, query: str) -> np.ndarray:
        toks = tokenize(query)
        if self.expand:
            extra = expand_tokens(toks)[len(toks):]
            base = np.asarray(self.bm25.get_scores(toks))
            return base + 0.5 * np.asarray(self.bm25.get_scores(extra)) if extra else base
        return np.asarray(self.bm25.get_scores(toks))

    def semantic_scores(self, query: str) -> np.ndarray:
        if self.expand and self.encoder.model is None:
            query = " ".join(expand_tokens(tokenize(query)))
        return self.encoder.doc_vecs @ self.encoder.encode_query(query)

    def detect_courses(self, query: str):
        index = {norm_course(c): c for c in self.courses}
        found = []
        for m in COURSE_RE.finditer(query):
            key = norm_course(m.group(1) + m.group(2))
            if key in index:
                found.append(index[key])
        if found:
            query = COURSE_RE.sub(lambda m: "" if norm_course(m.group(1) + m.group(2)) in index else m.group(0), query)
        return found, query

    def search(self, query: str, method: str = "hybrid", k: int = 5, courses=None,
               auto_course: bool = True) -> list[Hit]:
        if auto_course:
            found, stripped = self.detect_courses(query)
            if found:
                courses = found
                query = stripped
        mask = self._mask(courses)
        if method == "hybrid":
            scores = self._rrf(query, mask)
        else:
            scores = {"keyword": self.keyword_scores, "bm25": self.bm25_scores,
                      "semantic": self.semantic_scores}[method](query)
        scores = np.where(mask, scores, -np.inf)
        if method in ("keyword", "bm25"):
            scores = np.where(scores > 0, scores, -np.inf)
        order = [i for i in np.argsort(-scores, kind="stable") if np.isfinite(scores[i])][:k]
        return [Hit(self.passages[i], float(scores[i]), r + 1, method) for r, i in enumerate(order)]

    def weak_match(self, query: str, hits: list[Hit]) -> bool:
        _, query = self.detect_courses(query)
        terms = set(expand_tokens(tokenize(query)))
        return not any(terms & set(self.tokens[self._index[h.passage.pid]]) for h in hits[:3])

    def _rrf(self, query: str, mask) -> np.ndarray:
        fused = np.zeros(len(self.passages))
        for s in (self.bm25_scores(query), self.semantic_scores(query)):
            s = np.where(mask, s, -np.inf)
            order = np.argsort(-s, kind="stable")
            ranks = np.empty(len(s))
            ranks[order] = np.arange(1, len(s) + 1)
            fused += 1.0 / (self.rrf_k + ranks)
        return fused


def highlight_terms(query: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(query.lower()) if t not in STOP and len(t) > 2]
