from __future__ import annotations

import calendar as pycal
import hashlib
import html
import re
import tempfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from coursepal.dates import events_table, extract_events, to_ics
from coursepal.parse import parse_pdf
from coursepal.retrieval import SearchEngine, highlight_terms, expand_tokens, tokenize

SAMPLE_DIR = Path(__file__).parent / "data" / "syllabi"
TYPE_COLORS = {"deadline": "#d9480f", "exam": "#7048e8", "admin": "#1c7ed6", "office_hours": "#2b8a3e"}

st.set_page_config(page_title="CoursePal", page_icon="📚", layout="wide")


@st.cache_resource(show_spinner="Parsing syllabi and building the index…")
def build_index(files: tuple[tuple[str, bytes], ...], force_lsa: bool):
    passages, problems = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for name, data in files:
            path = Path(tmp) / name
            path.write_bytes(data)
            if not data.lstrip()[:5].startswith(b"%PDF"):
                problems.append((name, "isn't a real PDF inside (often a saved web page or login page "
                                       "with a .pdf name). Re-download it, or open it and use File > Export as PDF."))
                continue
            try:
                found = parse_pdf(path)
            except Exception as e:
                problems.append((name, f"couldn't be read ({type(e).__name__}). Try re-saving it as a PDF."))
                continue
            if not found:
                problems.append((name, "has no selectable text, probably a scanned image. "
                                       "Scanned PDFs need OCR, which CoursePal doesn't support."))
            passages.extend(found)
    engine = SearchEngine(passages, force_lsa=force_lsa) if passages else None
    return passages, engine, problems


def load_files(uploaded, use_samples):
    files = []
    if use_samples:
        files += [(p.name, p.read_bytes()) for p in sorted(SAMPLE_DIR.glob("*.pdf"))]
    for f in uploaded or []:
        files.append((f.name, f.getvalue()))
    return tuple(files)


def highlight(text: str, terms: list[str]) -> str:
    out = html.escape(text)
    for t in sorted(set(terms), key=len, reverse=True):
        out = re.sub(rf"(?i)\b({re.escape(t)}\w*)", r"<mark>\1</mark>", out)
    return out


with st.sidebar:
    st.title("📚 CoursePal")
    st.caption("Smart syllabus search and deadline calendar")
    uploaded = st.file_uploader("Upload syllabus PDFs", type=["pdf"], accept_multiple_files=True)
    use_samples = st.checkbox("Include sample syllabi", value=not uploaded)
    st.divider()
    st.subheader("Semester")
    sem_start = st.date_input("First day of classes", date(2026, 8, 24),
                              help="Used to resolve dates like 'Friday of Week 5'.")
    sem_end = st.date_input("Last day of finals", date(2026, 12, 18))
    st.divider()
    method = st.selectbox("Retrieval method", ["hybrid", "bm25", "semantic", "keyword"],
                          help="hybrid = BM25 + semantic merged with Reciprocal Rank Fusion. "
                               "keyword = Ctrl+F-style baseline.")
    top_k = st.slider("Results to show", 1, 10, 5)
    force_lsa = st.checkbox("Offline semantic model (LSA)", value=False,
                            help="Use TF-IDF+SVD instead of downloading the MiniLM sentence-transformer.")

files = load_files(uploaded, use_samples)
if not files:
    st.info("Upload one or more syllabus PDFs (or tick *Include sample syllabi*) to get started.")
    st.stop()

passages, engine, problems = build_index(files, force_lsa)
for name, why in problems:
    st.warning(f"Skipped **{name}**: it {why}")
if engine is None:
    st.error("None of the files could be indexed. Upload a different PDF or tick *Include sample syllabi*.")
    st.stop()
courses = engine.courses
with st.sidebar:
    course_filter = st.multiselect("Limit to courses", courses)
    st.caption(f"{len(files)} files · {len(passages)} passages · semantic: `{engine.encoder.kind}`")

tab_search, tab_cal, tab_passages = st.tabs(["🔎 Ask", "🗓️ Calendar", "📄 Parsed passages"])

with tab_search:
    examples = ["What is the late penalty?", "When are TA office hours for ECE 280?",
                "How much is the midterm worth?", "Last day to drop the class",
                "Can I get an extension in HIST 345?"]
    st.markdown("**Try:** " + " · ".join(f"`{e}`" for e in examples))
    query = st.text_input("Ask a question about your courses", placeholder="e.g. what is the late penalty for homework?")

    if query:
        detected, _ = engine.detect_courses(query)
        if detected and not course_filter:
            st.caption(f"Detected course in question: **{', '.join(detected)}**")
        hits = engine.search(query, method=method, k=top_k, courses=course_filter or None)
        terms = highlight_terms(query)
        if engine.expand:
            toks = tokenize(query)
            terms += [t for t in expand_tokens(toks)[len(toks):]]
        if not hits:
            st.warning("No matching passages. Try rephrasing, or switch to the hybrid or semantic method.")
        elif engine.weak_match(query, hits):
            st.info("None of these passages share words with your question, so the syllabus may not cover it. "
                    "These are the closest matches.")
        for h in hits:
            p = h.passage
            with st.container(border=True):
                st.markdown(f"**#{h.rank} · {p.course}** — *{p.section or 'Untitled section'}* "
                            f"<span style='color:gray'>(page {p.page} · {p.kind} · {p.source})</span>",
                            unsafe_allow_html=True)
                st.markdown(highlight(p.text, terms), unsafe_allow_html=True)
                st.caption(f"score {h.score:.4f} · id {p.pid}")

        with st.expander("Compare all retrieval methods for this question"):
            cols = st.columns(4)
            for col, m in zip(cols, SearchEngine.METHODS):
                with col:
                    st.markdown(f"**{m}**")
                    for h in engine.search(query, method=m, k=3, courses=course_filter or None):
                        st.markdown(f"{h.rank}. *{h.passage.course}* — {h.passage.text[:80]}…")

with tab_cal:
    events = extract_events(passages, sem_start, sem_end)
    if course_filter:
        events = [e for e in events if e.course in course_filter]
    c1, c2 = st.columns([3, 1])
    with c1:
        kinds = st.multiselect("Show", ["deadline", "exam", "admin", "office_hours"],
                               default=["deadline", "exam", "admin", "office_hours"])
    events = [e for e in events if e.kind in kinds]
    with c2:
        st.download_button("⬇️ Download .ics", to_ics(events), "coursepal.ics", "text/calendar",
                           help="Import into Google Calendar, Apple Calendar or Outlook.")

    by_day = defaultdict(list)
    for e in events:
        if e.recurring_weekly:
            d = e.start.date()
            while d <= (e.until or sem_end):
                by_day[d].append(e)
                d += timedelta(days=7)
        else:
            by_day[e.start.date()].append(e)

    months = []
    d = date(sem_start.year, sem_start.month, 1)
    while d <= sem_end:
        months.append(d)
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    today = date.today()
    default_m = next((i for i, m in enumerate(months) if m.year == today.year and m.month == today.month), 0)
    month = st.select_slider("Month", options=months, value=months[default_m],
                             format_func=lambda m: m.strftime("%B %Y"))

    cal = pycal.Calendar(firstweekday=6)
    cells = ["<table class='cp-cal'><tr>" + "".join(f"<th>{d}</th>" for d in
             ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]) + "</tr>"]
    for week in cal.monthdatescalendar(month.year, month.month):
        cells.append("<tr>")
        for day in week:
            faded = "faded" if day.month != month.month else ""
            items = "".join(
                f"<div class='ev' style='border-left:3px solid {TYPE_COLORS[e.kind]}' "
                f"title='{html.escape(e.source_text)}'><b>{html.escape(e.course)}</b> "
                f"{'' if e.all_day else e.start.strftime('%I:%M%p').lstrip('0').lower() + ' '}{html.escape(e.title)}</div>"
                for e in sorted(by_day.get(day, []), key=lambda x: x.start.time()))
            cells.append(f"<td class='{faded}'><div class='dn'>{day.day}</div>{items}</td>")
        cells.append("</tr>")
    cells.append("</table>")
    st.markdown("""<style>
      .cp-cal{width:100%;border-collapse:collapse;table-layout:fixed}
      .cp-cal th{padding:4px;font-size:.8rem;color:#666}
      .cp-cal td{border:1px solid rgba(128,128,128,.3);vertical-align:top;height:95px;padding:3px;font-size:.72rem}
      .cp-cal td.faded{opacity:.35}
      .cp-cal .dn{font-weight:600;font-size:.8rem}
      .cp-cal .ev{margin:2px 0;padding:1px 4px;background:rgba(128,128,128,.08);border-radius:3px;
                   white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
      </style>""" + "".join(cells), unsafe_allow_html=True)
    st.caption("Hover an event to see the syllabus sentence it came from. "
               + " ".join(f"<span style='color:{c}'>■</span> {k}" for k, c in TYPE_COLORS.items()),
               unsafe_allow_html=True)

    st.subheader("Upcoming list")
    rows = [r for r in events_table(events)]
    if rows:
        df = pd.DataFrame(rows).drop(columns=["Date"])
        st.dataframe(df, width="stretch", hide_index=True)
    else:
        st.info("No dated events found.")

with tab_passages:
    st.caption("How each PDF was split into passages. Table rows become their own passages; "
               "two-column pages are read column by column.")
    df = pd.DataFrame([{"id": p.pid, "course": p.course, "section": p.section, "page": p.page,
                        "kind": p.kind, "text": p.text} for p in passages
                       if not course_filter or p.course in course_filter])
    st.dataframe(df, width="stretch", hide_index=True)
