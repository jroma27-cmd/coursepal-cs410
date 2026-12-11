from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from pathlib import Path
from statistics import median

import pdfplumber

MAX_WORDS = 90
OVERLAP = 25


@dataclass
class Passage:
    pid: str
    course: str
    section: str
    text: str
    page: int
    kind: str = "text"
    source: str = ""
    meta: dict = field(default_factory=dict)

    @property
    def full_text(self) -> str:
        return f"{self.section}. {self.text}" if self.section else self.text

    def to_dict(self):
        return asdict(self)


def _clean(s: str) -> str:
    s = (s or "").replace("–", "-").replace("—", "-").replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip()


def _inside(word, bbox, pad=1.0) -> bool:
    x0, top, x1, bottom = bbox
    cx = (word["x0"] + word["x1"]) / 2
    cy = (word["top"] + word["bottom"]) / 2
    return x0 - pad <= cx <= x1 + pad and top - pad <= cy <= bottom + pad


def _is_two_column(words, page_width) -> bool:
    if len(words) < 40:
        return False
    mid = page_width / 2
    crossing = sum(1 for w in words if w["x0"] < mid - 2 < w["x1"] or w["x0"] < mid + 2 < w["x1"])
    left = sum(1 for w in words if w["x1"] <= mid)
    right = sum(1 for w in words if w["x0"] >= mid)
    return crossing / len(words) < 0.02 and min(left, right) >= max(15, 0.08 * len(words))


def _group_lines(words, tol=3.0):
    words = sorted(words, key=lambda w: (round(w["top"]), w["x0"]))
    lines, cur, cur_top = [], [], None
    for w in words:
        if cur_top is None or abs(w["top"] - cur_top) <= tol:
            cur.append(w)
            cur_top = w["top"] if cur_top is None else cur_top
        else:
            lines.append(cur)
            cur, cur_top = [w], w["top"]
    if cur:
        lines.append(cur)
    out = []
    for ln in lines:
        ln.sort(key=lambda w: w["x0"])
        out.append({
            "text": _clean(" ".join(w["text"] for w in ln)),
            "size": max(w.get("size", 0) for w in ln),
            "bold": all("bold" in (w.get("fontname") or "").lower() for w in ln),
            "top": min(w["top"] for w in ln),
        })
    return out


HEADER_PATTERNS = [
    re.compile(r"^(\d+(\.\d+)*\.?|[IVX]+\.)\s+[A-Z][\w&/ ,'-]{2,60}$"),
]


def _is_header(line, body_size) -> bool:
    t = line["text"]
    if not t or len(t.split()) > 10 or t.endswith((".", ",", ";")) and not re.match(r"^\d+\.", t):
        return False
    if line["size"] >= body_size * 1.15:
        return True
    if line["bold"] and len(t) < 70:
        return True
    if any(p.match(t) for p in HEADER_PATTERNS):
        return True
    letters = [c for c in t if c.isalpha()]
    return len(letters) >= 4 and all(c.isupper() for c in letters) and len(t) < 60


SENT_SPLIT = re.compile(r"(?<=[.!?;])\s+(?=[A-Z(\"'])")


def _windows(words, max_words=MAX_WORDS, overlap=OVERLAP):
    if len(words) <= max_words:
        return [" ".join(words)]
    sents = [x.split() for x in SENT_SPLIT.split(" ".join(words)) if x.strip()]
    out, cur = [], []
    for sent in sents:
        if cur and len(cur) + len(sent) > max_words:
            out.append(" ".join(cur))
            carry = []
            for prev in reversed(_split_sents(cur)):
                if len(carry) + len(prev) > overlap:
                    break
                carry = prev + carry
            cur = carry
        cur = cur + sent
        while len(cur) > max_words * 1.6:
            out.append(" ".join(cur[:max_words]))
            cur = cur[max_words - overlap:]
    if cur and (not out or " ".join(cur) not in out[-1]):
        out.append(" ".join(cur))
    return out


def _split_sents(words):
    return [x.split() for x in SENT_SPLIT.split(" ".join(words)) if x.strip()]


def _table_rows(table_data):
    rows = [[_clean(c) for c in r] for r in table_data if r and any(c for c in r)]
    if len(rows) < 2:
        return rows[0:0], rows
    return rows[0], rows[1:]


COURSE_CODE = re.compile(r"(?<![A-Za-z])([A-Z]{2,5})[ _-]?(\d{3}[A-Z]?)(?!\d)")


def course_name_from(pdf, path: Path) -> str:
    title = ""
    try:
        page = pdf.pages[0]
        if page.chars:
            big = max(c["size"] for c in page.chars)
            title_words = [w for w in page.extract_words(extra_attrs=["size"]) if w["size"] >= big - 0.5]
            title = _clean(" ".join(w["text"] for w in title_words[:12]))
        first_text = page.extract_text() or ""
    except Exception:
        first_text = ""
    stem = path.stem.replace("_syllabus", "")
    text_lines = [ln for ln in first_text.splitlines() if not re.search(r"prereq|requisite", ln, re.I)]
    for src in (stem, title, "\n".join(text_lines)):
        m = COURSE_CODE.search(src)
        if m:
            return f"{m.group(1)} {m.group(2)}"
    return title[:40] if title else stem.replace("_", " ")


BOILERPLATE_RES = [
    re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4},?\s+\d{1,2}:\d{2}\s*(AM|PM)\b", re.I),
    re.compile(r"^https?://\S+\s+\d+/\d+$"),
    re.compile(r"^(page\s+)?\d+\s*(/|of)\s*\d+$", re.I),
]


def _norm_line(t: str) -> str:
    return re.sub(r"\d+", "#", t.lower()).strip()


def _boilerplate_lines(pdf) -> set[str]:
    if len(pdf.pages) < 3:
        return set()
    counts: dict[str, int] = {}
    for page in pdf.pages:
        seen = {_norm_line(ln["text"]) for ln in _group_lines(page.extract_words())}
        for t in seen:
            counts[t] = counts.get(t, 0) + 1
    return {t for t, c in counts.items() if c >= max(2, len(pdf.pages) / 2) and len(t) > 3}


def _is_boilerplate(text: str, repeated: set[str]) -> bool:
    return _norm_line(text) in repeated or any(r.search(text) for r in BOILERPLATE_RES)


def parse_pdf(path: str | Path, course: str | None = None) -> list[Passage]:
    path = Path(path)
    passages: list[Passage] = []
    with pdfplumber.open(path) as pdf:
        course = course or course_name_from(pdf, path)
        repeated = _boilerplate_lines(pdf)
        section = ""
        buf: list[str] = []
        buf_page = 1
        counter = 0

        def flush():
            nonlocal buf, counter
            words = " ".join(buf).split()
            if words:
                for chunk in _windows(words):
                    counter += 1
                    passages.append(Passage(f"{path.stem}#{counter}", course, section, chunk, buf_page,
                                            "text", path.name))
            buf = []

        for pno, page in enumerate(pdf.pages, start=1):
            words = page.extract_words(extra_attrs=["size", "fontname"], keep_blank_chars=False, use_text_flow=False)
            body_size = median([w["size"] for w in words]) if words else 10
            tables = page.find_tables()
            table_boxes = [t.bbox for t in tables]
            table_items = []
            for t in tables:
                header, rows = _table_rows(t.extract())
                table_items.append((t.bbox[1], header, rows))
            text_words = [w for w in words if not any(_inside(w, b) for b in table_boxes)]
            if _is_two_column(text_words, page.width):
                mid = page.width / 2
                cols = [[w for w in text_words if w["x1"] <= mid + 2], [w for w in text_words if w["x1"] > mid + 2]]
            else:
                cols = [text_words]

            events = []
            for ci, col in enumerate(cols):
                for ln in _group_lines(col):
                    events.append(((ci, ln["top"]), "line", ln))
            for top, header, rows in table_items:
                events.append(((0, top), "table", (header, rows)))
            events.sort(key=lambda e: e[0])

            for _, kind, item in events:
                if kind == "line" and _is_boilerplate(item["text"], repeated):
                    continue
                if kind == "line":
                    if _is_header(item, body_size):
                        flush()
                        section = item["text"]
                        buf_page = pno
                    else:
                        if not buf:
                            buf_page = pno
                        buf.append(item["text"])
                else:
                    flush()
                    header, rows = item
                    for r in rows:
                        if header and len(header) == len(r):
                            cells = [f"{h}: {v}" for h, v in zip(header, r) if v]
                        else:
                            cells = [v for v in r if v]
                        if not cells:
                            continue
                        counter += 1
                        passages.append(Passage(f"{path.stem}#{counter}", course, section, " | ".join(cells), pno,
                                                "table", path.name,
                                                meta={"columns": header, "row": r}))
        flush()

    for p in passages:
        p.text = re.sub(r"([a-z])- ([a-z])", r"\1\2", p.text)
        p.text = re.sub(r"(\d)- (\d)", r"\1-\2", p.text)
    return passages


def parse_folder(folder: str | Path) -> list[Passage]:
    out = []
    for f in sorted(Path(folder).glob("*.pdf")):
        out.extend(parse_pdf(f))
    return out


if __name__ == "__main__":
    import sys
    for p in parse_folder(sys.argv[1] if len(sys.argv) > 1 else "data/syllabi"):
        print(f"[{p.pid}] ({p.course} | {p.section} | p{p.page} | {p.kind}) {p.text[:110]}")
