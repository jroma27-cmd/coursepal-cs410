from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .parse import Passage

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
DAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}

MONTH_PAT = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
DAY_PAT = r"(mon(?:day)?s?|tue(?:s(?:day)?)?s?|wed(?:nesday)?s?|thu(?:r(?:s(?:day)?)?)?s?|fri(?:day)?s?|sat(?:urday)?s?|sun(?:day)?s?)"
TIME_PAT = r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?"

RE_MONTH_DATE = re.compile(rf"\b{MONTH_PAT}\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s*(\d{{4}}))?\b", re.I)
RE_NUM_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")
RE_WEEK_REL = re.compile(rf"\b{DAY_PAT}\s+(?:of\s+)?week\s+(\d{{1,2}})\b|\bweek\s+(\d{{1,2}})(?:,|\s)\s*{DAY_PAT}\b", re.I)
RE_WEEKS_LIST = re.compile(rf"\b{DAY_PAT}\s+of\s+weeks\s+((?:\d{{1,2}}\s*(?:,|and|&)?\s*)+)", re.I)
RE_SINGLE_TIME = re.compile(r"\b(\d{1,2}):(\d{2})\s*(am|pm)\b|\b(\d{1,2})\s*(am|pm)\b|\b(noon|midnight)\b", re.I)
RE_TIME_RANGE = re.compile(rf"{TIME_PAT}\s*(?:-|to|until)\s*{TIME_PAT}", re.I)
RE_DAY_LIST = re.compile(rf"\b{DAY_PAT}\b(?:\s*(?:/|,|and|&)\s*{DAY_PAT}\b)*", re.I)

EVENT_WORDS = re.compile(r"\b(due|deadline|exam|midterm|final|quiz|quizzes|drop|withdraw|proposal|paper|essay|presentation|project|hw\d*|mp\d+)\b", re.I)
OH_WORDS = re.compile(r"\b(office hours?|student hours?|drop-?in hours?|help hours?|consultation hours?|open hours?)\b", re.I)

LABELS = [
    (r"\bfinal exam", "Final exam"), (r"\bmidterm", "Midterm exam"), (r"\bfinal project", "Final project"),
    (r"\bproposal", "Proposal"), (r"\b(drop|withdraw)", "Drop deadline"), (r"\bquiz(zes)?\b", "Quizzes"),
    (r"\bexam\b", "Exam"), (r"\b(homework|hw\s?\d+)", "Homework"), (r"\bproject\b", "Project"),
    (r"\b(paper|essay)\b", "Paper"), (r"\bpresentation", "Presentation"),
]


@dataclass
class Event:
    course: str
    title: str
    start: datetime
    end: datetime | None = None
    all_day: bool = False
    recurring_weekly: bool = False
    until: date | None = None
    location: str = ""
    source_pid: str = ""
    source_text: str = ""
    kind: str = "deadline"
    extra: dict = field(default_factory=dict)


def _day_index(token: str) -> int:
    return DAYS[token.lower()[:3]]


def _to_time(h, m, ampm, default_pm=None) -> time:
    h, m = int(h), int(m or 0)
    ampm = (ampm or "").lower().replace(".", "")
    if ampm == "pm" and h < 12:
        h += 12
    elif ampm == "am" and h == 12:
        h = 0
    elif not ampm and default_pm and h < 8:
        h += 12
    return time(min(h, 23), min(m, 59))


def parse_time_range(text: str):
    m = RE_TIME_RANGE.search(text)
    if not m:
        return None
    h1, m1, ap1, h2, m2, ap2 = m.groups()
    if not (ap1 or ap2 or m1 or m2):
        return None
    end = _to_time(h2, m2, ap2, default_pm=True)
    start_ap = ap1 or (ap2 if int(h1) <= int(h2) or int(h1) == 12 else ("am" if (ap2 or "").lower().startswith("p") else "pm"))
    start = _to_time(h1, m1, start_ap, default_pm=True)
    return start, end


def parse_single_time(text: str) -> time | None:
    m = RE_SINGLE_TIME.search(text)
    if not m:
        return None
    if m.group(6):
        return time(12, 0) if m.group(6).lower() == "noon" else time(23, 59)
    if m.group(1):
        return _to_time(m.group(1), m.group(2), m.group(3))
    return _to_time(m.group(4), 0, m.group(5))


def find_dates(text: str, sem_start: date, sem_end: date):
    out = []
    for m in RE_MONTH_DATE.finditer(text):
        mon = MONTHS[m.group(1)[:3].lower()]
        day = int(m.group(2))
        year = int(m.group(3)) if m.group(3) else _infer_year(mon, sem_start, sem_end)
        try:
            out.append((date(year, mon, day), m.span()))
        except ValueError:
            pass
    for m in RE_NUM_DATE.finditer(text):
        mon, day, yr = int(m.group(1)), int(m.group(2)), m.group(3)
        if not (1 <= mon <= 12 and 1 <= day <= 31):
            continue
        year = (int(yr) + 2000 if yr and len(yr) == 2 else int(yr)) if yr else _infer_year(mon, sem_start, sem_end)
        try:
            out.append((date(year, mon, day), m.span()))
        except ValueError:
            pass
    for m in RE_WEEK_REL.finditer(text):
        day_tok = m.group(1) or m.group(4)
        week = int(m.group(2) or m.group(3))
        out.append((resolve_week_day(sem_start, week, _day_index(day_tok)), m.span()))
    for m in RE_WEEKS_LIST.finditer(text):
        for wk in re.findall(r"\d{1,2}", m.group(2)):
            out.append((resolve_week_day(sem_start, int(wk), _day_index(m.group(1))), m.span()))
    out.sort(key=lambda x: x[1][0])
    return out


def _infer_year(month: int, sem_start: date, sem_end: date) -> int:
    for y in (sem_start.year, sem_end.year):
        try:
            d = date(y, month, 1)
        except ValueError:
            continue
        if date(sem_start.year, sem_start.month, 1) <= d <= sem_end:
            return y
    return sem_start.year


def resolve_week_day(sem_start: date, week: int, weekday: int) -> date:
    week1_monday = sem_start - timedelta(days=sem_start.weekday())
    return week1_monday + timedelta(weeks=week - 1, days=weekday)


def _sentences(text: str):
    if " | " in text:
        return [text]
    return [s.strip() for s in re.split(r"(?<=[.;])\s+(?=[A-Z])", text) if s.strip()]


def _classify(s: str) -> str:
    low = s.lower()
    if re.search(r"\b(drop|withdraw)\b", low):
        return "admin"
    if re.search(r"\b(exam|midterm|final exam|quiz)", low):
        return "exam"
    return "deadline"


def _title_for(sentence: str, passage: Passage) -> str:
    if passage.kind == "table" and passage.meta.get("columns"):
        cols = [c.lower() for c in passage.meta["columns"]]
        row = passage.meta["row"]
        for key in ("due", "assignment", "item", "event"):
            if key in cols:
                v = row[cols.index(key)]
                if v and not find_dates(v, date(2000, 1, 1), date(2000, 12, 31)) and EVENT_WORDS.search(v):
                    return _shorten(v + (" due" if key == "assignment" else ""))
                if v and key != "due" and EVENT_WORDS.search(v):
                    return _shorten(v + (" due" if key == "assignment" else ""))
    t = _shorten(sentence)
    if len(t.split()) > 10 or len(t) > 65:
        low = sentence.lower()
        for pat, label in LABELS:
            hits = [m.start() for m in re.finditer(pat, low)]
            if hits:
                due = re.search(r"\b(due|deadline)\b", low) and label not in ("Drop deadline",) and "exam" not in label.lower()
                return label + (" deadline" if due else "")
    return t[0].upper() + t[1:] if t else t


def _shorten(s: str, n: int = 70) -> str:
    s = re.sub(r"\s+at\s+\d{1,2}:\d{2}\s*(am|pm)", "", s, flags=re.I)
    s = RE_MONTH_DATE.sub("", s)
    s = RE_WEEKS_LIST.sub("", s)
    s = re.sub(r"(from\s+)?" + TIME_PAT.replace("(", "(?:").replace("(?:?:", "(?:") + r"\s*(-|to)\s*\d{1,2}(:\d{2})?\s*(am|pm)", "", s, flags=re.I)
    s = re.sub(r"\s+on\s+(mon|tue|wed|thu|fri|sat|sun)[a-z]*\b", "", s, flags=re.I)
    s = re.sub(r"\s+(is|are),", "", s)
    s = re.sub(r"\s+,", ",", s)
    s = RE_WEEK_REL.sub("", s)
    s = re.sub(r"^(and|but|then)\s+", "", s.strip(), flags=re.I)
    s = re.sub(r"^the\s+(?=[a-z])", "", s.strip())
    s = re.sub(r"\b(is|are)\s+(due|on)\s*$", r"due", s.strip(" ,.;"))
    s = re.sub(r"\s+(is|are|on)\s*$", "", s.strip(" ,.;"))
    s = re.sub(r"\s+(on|by)\s*[,.]?\s*$", "", s.strip(" ,.-|"))
    s = re.sub(r"\s{2,}", " ", s).strip(" ,.-|")
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def extract_events(passages: list[Passage], sem_start: date, sem_end: date) -> list[Event]:
    events: list[Event] = []
    seen = set()
    for p in passages:
        if OH_WORDS.search(p.section) or OH_WORDS.search(p.text):
            events.extend(_office_hours(p, sem_start, sem_end))
            continue
        for s in _sentences(p.text):
            if not EVENT_WORDS.search(s) and not EVENT_WORDS.search(p.section):
                continue
            dates = find_dates(s, sem_start, sem_end)
            if not dates:
                continue
            if p.kind == "table" and p.meta.get("columns"):
                cols = [c.lower() for c in p.meta["columns"]]
                if "due" in cols:
                    due_cell = p.meta["row"][cols.index("due")]
                    if not due_cell.strip():
                        continue
                    dd = find_dates(due_cell, sem_start, sem_end)
                    if dd:
                        dates = dd
                        s = due_cell
                    else:
                        continue
            clauses = _split_on_dates(s, dates)
            for d, clause in clauses:
                if not (sem_start - timedelta(days=7) <= d <= sem_end + timedelta(days=14)):
                    continue
                t_range = parse_time_range(clause)
                t_single = parse_single_time(clause)
                title = _title_for(clause, p)
                key = (p.course, d, title.lower()[:30])
                if key in seen:
                    continue
                seen.add(key)
                ev = Event(course=p.course, title=title, start=datetime.combine(d, time(0, 0)),
                           all_day=True, source_pid=p.pid, source_text=s, kind=_classify(clause))
                if t_range:
                    ev.start = datetime.combine(d, t_range[0])
                    ev.end = datetime.combine(d, t_range[1])
                    ev.all_day = False
                elif t_single:
                    ev.start = datetime.combine(d, t_single)
                    ev.end = ev.start
                    ev.all_day = False
                events.append(ev)
    events = _dedupe(events)
    events.sort(key=lambda e: (e.start, e.course))
    return events


def _dedupe(events: list[Event]) -> list[Event]:
    best: dict = {}
    out = []
    for e in events:
        if e.kind not in ("exam", "admin") or e.recurring_weekly:
            out.append(e)
            continue
        key = (e.course, e.start.date(), e.kind)
        cur = best.get(key)
        if cur is None or (cur.all_day and not e.all_day) or (cur.all_day == e.all_day and len(e.title) < len(cur.title)):
            best[key] = e
    return out + list(best.values())


def _split_on_dates(sentence: str, dates):
    if len(dates) <= 1:
        return [(dates[0][0], sentence)] if dates else []
    out, prev_end, by_span = [], 0, {}
    for i, (d, (a, b)) in enumerate(dates):
        if (a, b) in by_span:
            out.append((d, by_span[(a, b)]))
            continue
        nxt = dates[i + 1][1][0] if i + 1 < len(dates) else len(sentence)
        chunk = sentence[prev_end:b]
        tail = sentence[b:nxt]
        tm = re.match(r"[^.;]*?(\d{1,2}:\d{2}\s*(am|pm)|\d{1,2}\s*(am|pm))", tail, re.I)
        if tm and len(tm.group(0)) < 25:
            chunk += tail[: tm.end()]
        out.append((d, chunk.strip(" ,.;")))
        by_span[(a, b)] = chunk.strip(" ,.;")
        prev_end = b
        m = re.search(r"[.;,]\s+|\band\s+", sentence[b:nxt])
        if m:
            prev_end = b + m.end()
    return out


def _office_hours(p: Passage, sem_start: date, sem_end: date) -> list[Event]:
    out = []
    pieces = [p.text] if p.kind == "table" else _sentences(p.text)
    for s in pieces:
        day_groups = list(RE_DAY_LIST.finditer(s))
        if not day_groups or not parse_time_range(s):
            continue
        who = _who(s, p)
        where = _where(s, p)
        for i, dm in enumerate(day_groups):
            seg_end = day_groups[i + 1].start() if i + 1 < len(day_groups) else len(s)
            tr = parse_time_range(s[dm.end():seg_end]) or parse_time_range(s)
            for tok in re.findall(rf"\b{DAY_PAT}\b", dm.group(0), re.I):
                wd = _day_index(tok)
                first = sem_start + timedelta(days=(wd - sem_start.weekday()) % 7)
                out.append(Event(course=p.course, title=f"Office hours: {who}" if who else "Office hours",
                                 start=datetime.combine(first, tr[0]), end=datetime.combine(first, tr[1]),
                                 recurring_weekly=True, until=sem_end, location=where,
                                 source_pid=p.pid, source_text=s, kind="office_hours"))
    return out


def _who(s: str, p: Passage) -> str:
    if p.kind == "table":
        cols = [c.lower() for c in p.meta.get("columns", [])]
        for key in ("who", "staff", "name", "instructor"):
            if key in cols:
                return p.meta["row"][cols.index(key)]
    sec = p.section.lower()
    if "instructor" in sec or "professor" in sec:
        return "Instructor"
    if "teaching assistant" in sec or re.search(r"\bta\b", sec):
        return "TA"
    m = re.search(r"((?:Dr|Prof|Professor)\.?\s+[A-Z][a-z]+(?:\s[A-Z][a-z]+)?|teaching assistant,?\s+[A-Z][a-z]+\s[A-Z][a-z]+|TA:?\s+[A-Z][a-z]+(?:\s[A-Z][a-z]+)?)", s)
    return m.group(1).replace("teaching assistant, ", "TA ").replace("teaching assistant ", "TA ") if m else ""


def _where(s: str, p: Passage) -> str:
    if p.kind == "table":
        cols = [c.lower() for c in p.meta.get("columns", [])]
        for key in ("where", "location", "room"):
            if key in cols:
                return p.meta["row"][cols.index(key)]
    m = re.search(r"\b(?:in|at)\s+((?:the\s+)?[A-Z][\w ]*?(?:Hall|Room|Library|Building|Lab)?\s?\d*[A-Z]?)(?=[,.]|\s+or\b|$)", s)
    if m:
        return m.group(1).strip()
    m = re.search(r"(?:^|,\s*)((?:\d+[A-Z]?\s+)?[A-Z][\w ]*(?:Building|Hall|Center|Library|Lab|Room\s*\w+|Zoom))\s*(?:,|\.|$)", s)
    return m.group(1).strip() if m else ""


def to_ics(events: list[Event], calname: str = "CoursePal") -> bytes:
    from icalendar import Calendar, Event as IEvent
    cal = Calendar()
    cal.add("prodid", "-//CoursePal//CS410//EN")
    cal.add("version", "2.0")
    cal.add("x-wr-calname", calname)
    for i, e in enumerate(events):
        ie = IEvent()
        ie.add("uid", f"coursepal-{i}-{e.source_pid}@coursepal")
        ie.add("summary", f"[{e.course}] {e.title}")
        if e.all_day:
            ie.add("dtstart", e.start.date())
            ie.add("dtend", e.start.date() + timedelta(days=1))
        else:
            ie.add("dtstart", e.start)
            ie.add("dtend", e.end if e.end and e.end > e.start else e.start + timedelta(minutes=30))
        if e.recurring_weekly and e.until:
            ie.add("rrule", {"freq": "weekly", "until": datetime.combine(e.until, time(23, 59))})
        if e.location:
            ie.add("location", e.location)
        ie.add("description", f"From syllabus: {e.source_text}")
        cal.add_component(ie)
    return cal.to_ical()


def events_table(events: list[Event]):
    rows = []
    for e in events:
        when = e.start.strftime("%a %b %d") if e.all_day else e.start.strftime("%a %b %d, %I:%M %p")
        if e.recurring_weekly:
            when = "Every " + e.start.strftime("%A, %I:%M %p") + (f"-{e.end.strftime('%I:%M %p')}" if e.end else "")
        rows.append({"Course": e.course, "When": when, "Event": e.title, "Type": e.kind,
                     "Location": e.location, "Date": e.start.date().isoformat(), "Source": e.source_pid})
    return rows
