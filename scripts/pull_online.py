"""Pull the online Lab's current dataset (questions, schemes, open answers) into a
seed-style JSON file for the local Lab (load it with scripts/load_local.ts).

The online API never returns reference marks directly. They are rebuilt from a closed
open run of ours: for answers in `disagreements` the reference is given; for the rest
the reference equals our harness marks point by point (checked: the rebuilt point
agreement must equal the Lab's own figure, or the script stops).

    python scripts/pull_online.py 1124      # run id of a closed open run on the current version
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import config  # noqa: E402
from harness.lab import Lab  # noqa: E402

OUT = config.ROOT / "data" / "online-v2.json"


def build(run_rec: dict, questions: list[dict], schemes: dict, answers: list[dict]) -> dict:
    score = run_rec["score"]
    dis = {d["answerId"]: d for d in score["disagreements"]}
    harness = {a["answerId"]: a["parsed"] for a in run_rec["answers"] if a["repeat"] == 1}

    qs = []
    for q in questions:
        pts = {l["label"]: l["points"] for l in schemes[q["id"]]["lines"]}
        qs.append({**{k: q[k] for k in ("id", "topic", "syllabusRef", "tier", "ao", "totalMarks", "stem")},
                   "lines": [{**{k: l[k] for k in ("label", "text", "marks", "answerLineUnit", "marked")},
                              "points": pts.get(l["label"], []) if l["marked"] else []}
                             for l in q["lines"]]})

    out, mism, total = [], 0, 0
    for a in answers:
        d = dis.get(a["id"])
        if d:
            ref = d["reference"]
            lines = {lab: {"marks": v["marks"], "reasons": v.get("reasons", []), "total": v["total"]}
                     for lab, v in ref["lines"].items()}
            reason, label = ref.get("reason", ""), d.get("label", "")
            hp = harness.get(a["id"])
            for lab, v in (lines.items() if hp else ()):  # the Lab leaves parse failures out of pointAgreement
                total += len(v["marks"])
                mism += sum(x != y for x, y in zip(v["marks"], hp[lab]["marks"]))
        else:
            parsed = harness[a["id"]]  # agreed => equals the reference point by point
            if parsed is None:
                raise SystemExit(f"{a['id']}: parse failure but not in disagreements")
            lines = {lab: {"marks": v["marks"], "reasons": [], "total": v["total"]} for lab, v in parsed.items()}
            reason, label = "", ""
            total += sum(len(v["marks"]) for v in lines.values())
        for lab, v in lines.items():
            v["text"] = a["lines"][lab]
        out.append({"id": a["id"], "questionId": a["questionId"], "label": label, "intent": "",
                    "tags": a.get("tags", []), "source": a.get("source", "synthetic"), "split": a["split"],
                    "grey": False, "markNeqFeedback": False, "reason": reason, "lines": lines})

    rebuilt = 1 - mism / total
    lab_figure = score["overall"]["pointAgreement"]
    if abs(rebuilt - lab_figure) > 1e-9:
        raise SystemExit(f"rebuilt point agreement {rebuilt} != Lab {lab_figure}: references unreliable")
    return {"datasetVersion": score["datasetVersion"], "fromRun": score["runId"], "questions": qs, "answers": out}


def main() -> None:
    run_id = int(sys.argv[1])
    rec = json.loads((config.RUNS_DIR / f"{run_id:04d}.json").read_text(encoding="utf-8"))
    if not rec["score"]["closed"] or rec["score"]["split"] != "open":
        raise SystemExit("need a closed open run")
    lab = Lab()
    answers = lab.answers(run_id)
    qids = sorted({a["questionId"] for a in answers})
    questions = [lab._req("GET", f"/questions/{q}", runId=run_id)["question"] for q in qids]
    schemes = {q: lab._req("GET", f"/questions/{q}/scheme", runId=run_id)["scheme"] for q in qids}
    data = build(rec, questions, schemes, answers)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(data['questions'])} questions, {len(data['answers'])} answers "
          f"(v{data['datasetVersion']}, references from run {run_id}) -> {OUT}")


if __name__ == "__main__":
    main()
