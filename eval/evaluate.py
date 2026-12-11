from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from coursepal.parse import parse_folder
from coursepal.retrieval import SearchEngine


def is_relevant(passage, item) -> bool:
    if passage.course != item["course"]:
        return False
    text = (passage.section + " " + passage.text).lower()
    return any(r.lower() in text for r in item["relevant"])


def evaluate(engine: SearchEngine, questions, method: str, depth: int = 10):
    per_q = []
    for item in questions:
        hits = engine.search(item["q"], method=method, k=depth, courses=[item["course"]], auto_course=False)
        rels = [is_relevant(h.passage, item) for h in hits]
        first = next((i + 1 for i, r in enumerate(rels) if r), None)
        per_q.append({
            "q": item["q"], "course": item["course"], "type": item.get("type", ""),
            "rr": 1.0 / first if first else 0.0,
            "p1": sum(rels[:1]) / 1, "p3": sum(rels[:3]) / 3,
            "hit3": float(any(rels[:3])), "hit5": float(any(rels[:5])),
            "top": hits[0].passage.text[:90] if hits else "(no results)",
        })
    n = len(per_q)
    agg = {m: sum(x[k] for x in per_q) / n for m, k in
           [("MRR", "rr"), ("P@1", "p1"), ("P@3", "p3"), ("Hit@3", "hit3"), ("Hit@5", "hit5")]}
    return agg, per_q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data" / "syllabi"))
    ap.add_argument("--questions", default=str(ROOT / "eval" / "questions.json"))
    ap.add_argument("--lsa", action="store_true", help="force offline LSA instead of sentence-transformers")
    ap.add_argument("--no-expand", action="store_true", help="disable thesaurus query expansion")
    ap.add_argument("--by-type", action="store_true")
    ap.add_argument("--course", nargs="+", help="only evaluate these courses, e.g. --course \"STAT 431\"")
    ap.add_argument("--failures", metavar="METHOD")
    ap.add_argument("--out", default=str(ROOT / "eval" / "results.md"))
    args = ap.parse_args()

    passages = parse_folder(args.data)
    questions = json.loads(Path(args.questions).read_text())
    engine = SearchEngine(passages, force_lsa=args.lsa, expand=not args.no_expand)
    missing = sorted({q["course"] for q in questions} - set(engine.courses))
    if missing:
        print(f"Skipping questions for courses not in {args.data}: {', '.join(missing)}")
        questions = [q for q in questions if q["course"] in engine.courses]
    if args.course:
        questions = [q for q in questions if q["course"] in args.course]

    lines = [f"Passages indexed: {len(passages)} | Questions: {len(questions)} | "
             f"Semantic encoder: {engine.encoder.kind} | Query expansion: {engine.expand}", "",
             "| Method | MRR | P@1 | P@3 | Hit@3 | Hit@5 |", "|---|---|---|---|---|---|"]
    all_per_q = {}
    for m in SearchEngine.METHODS:
        agg, per_q = evaluate(engine, questions, m)
        all_per_q[m] = per_q
        lines.append(f"| {m} | " + " | ".join(f"{agg[k]:.3f}" for k in ("MRR", "P@1", "P@3", "Hit@3", "Hit@5")) + " |")

    if args.by_type:
        types = sorted({q.get("type", "") for q in questions})
        lines += ["", "MRR by question type:", "",
                  "| Type | n | " + " | ".join(SearchEngine.METHODS) + " |",
                  "|---|---|" + "---|" * len(SearchEngine.METHODS)]
        for t in types:
            row = [t, str(sum(1 for q in questions if q.get("type") == t))]
            for m in SearchEngine.METHODS:
                xs = [x["rr"] for x in all_per_q[m] if x["type"] == t]
                row.append(f"{sum(xs) / len(xs):.3f}")
            lines.append("| " + " | ".join(row) + " |")

    if args.failures:
        lines += ["", f"Questions where '{args.failures}' did not rank a relevant passage first:", ""]
        for x in all_per_q[args.failures]:
            if x["rr"] < 1:
                lines.append(f"- [{x['course']}] {x['q']}  (RR={x['rr']:.2f})  top: {x['top']}")

    report = "\n".join(lines)
    print(report)
    Path(args.out).write_text(report + "\n")
    print(f"\nSaved to {args.out}")


if __name__ == "__main__":
    main()
