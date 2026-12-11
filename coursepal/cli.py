import argparse
from datetime import date

from .dates import events_table, extract_events, to_ics
from .parse import parse_folder
from .retrieval import SearchEngine


def main():
    ap = argparse.ArgumentParser(prog="coursepal")
    ap.add_argument("--data", default="data/syllabi", help="folder of syllabus PDFs")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--method", default="hybrid", choices=SearchEngine.METHODS)
    s.add_argument("--k", type=int, default=5)
    s.add_argument("--lsa", action="store_true")

    c = sub.add_parser("calendar")
    c.add_argument("--start", default="2026-08-24")
    c.add_argument("--end", default="2026-12-18")
    c.add_argument("--ics")

    sub.add_parser("passages")
    a = ap.parse_args()

    passages = parse_folder(a.data)
    if a.cmd == "search":
        eng = SearchEngine(passages, force_lsa=a.lsa)
        for h in eng.search(a.query, a.method, a.k):
            p = h.passage
            print(f"#{h.rank} [{p.course} | {p.section} | p{p.page}] ({h.score:.4f})\n    {p.text}\n")
    elif a.cmd == "calendar":
        evs = extract_events(passages, date.fromisoformat(a.start), date.fromisoformat(a.end))
        for r in events_table(evs):
            print(f"{r['Course']:<10} {r['When']:<36} {r['Event']}")
        if a.ics:
            open(a.ics, "wb").write(to_ics(evs))
            print(f"\nWrote {len(evs)} events to {a.ics}")
    else:
        for p in passages:
            print(f"[{p.pid}] ({p.course} | {p.section} | p{p.page} | {p.kind}) {p.text}")


if __name__ == "__main__":
    main()
