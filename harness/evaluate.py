"""Offline replay of saved marker outputs against a local dataset snapshot.

This module never contacts the Marking Lab or a model provider.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import post


def _total(parsed: dict | None, line_labels: list[str]) -> int | None:
    if parsed is None:
        return None
    return sum(parsed[label]["total"] for label in line_labels if label in parsed)


def _stats(rows: list[dict]) -> dict:
    n = len(rows)
    parse_failures = 0
    exact = 0
    line_count = line_matches = point_count = point_matches = 0
    errors = []

    for row in rows:
        parsed, gold = row["parsed"], row["answer"]
        if parsed is None:
            parse_failures += 1
        else:
            labels = list(gold["lines"])
            total = _total(parsed, labels)
            expected = sum(line["total"] for line in gold["lines"].values())
            error = total - expected
            errors.append(error)
            exact += error == 0

        question_lines = {line["label"]: line for line in row["question"]["lines"]}
        for label, expected in gold["lines"].items():
            line_count += 1
            got = parsed.get(label) if parsed is not None else None
            if got is not None and got["total"] == expected["total"]:
                line_matches += 1
            if got is not None and "marks" in got:
                for i, expected_mark in enumerate(expected["marks"]):
                    point_count += 1
                    if i < len(got["marks"]) and got["marks"][i] == expected_mark:
                        point_matches += 1
            scheme_line = question_lines.get(label)
            if scheme_line is None or not scheme_line.get("marked"):
                raise ValueError(f"dataset answer {gold['id']} refers to unknown marked line {label}")

    return {
        "results": n,
        "parseFailures": parse_failures,
        "exactTotalAgreement": exact / n if n else None,
        "lineAgreement": line_matches / line_count if line_count else None,
        "pointAgreement": point_matches / point_count if point_count else None,
        "meanAbsError": sum(abs(error) for error in errors) / len(errors) if errors else None,
        "bias": sum(errors) / len(errors) if errors else None,
    }


def _summary(rows: list[dict]) -> dict:
    def grouped(key):
        groups: dict[str, list[dict]] = {}
        for row in rows:
            for value in key(row):
                groups.setdefault(value, []).append(row)
        return {name: _stats(group) for name, group in sorted(groups.items())}

    return {
        "overall": _stats(rows),
        "byQuestion": grouped(lambda row: [row["answer"]["questionId"]]),
        "byTag": grouped(lambda row: row["answer"].get("tags", []) or ["(untagged)"]),
    }


def evaluate(run: dict, dataset: dict, rules: list[str]) -> dict:
    """Compare saved model marks with the same marks after local post-processing."""
    run_version = run.get("dataset_version", run.get("datasetVersion"))
    dataset_version = dataset.get("datasetVersion")
    if run_version is not None and dataset_version is not None and run_version != dataset_version:
        raise ValueError(f"run dataset version {run_version} does not match snapshot {dataset_version}")
    if rules and run.get("profile", {}).get("scheme", "on") == "off":
        raise ValueError("post rules require a run that used the mark scheme")

    answers = {answer["id"]: answer for answer in dataset["answers"]}
    questions = {question["id"]: question for question in dataset["questions"]}
    baseline_rows, processed_rows, changes = [], [], []

    for saved in run["answers"]:
        answer_id = saved["answerId"]
        if answer_id not in answers:
            raise ValueError(f"saved run answer {answer_id} is missing from the dataset snapshot")
        answer = answers[answer_id]
        question_id = saved["questionId"]
        if answer["questionId"] != question_id or question_id not in questions:
            raise ValueError(f"question mismatch for saved run answer {answer_id}")

        question = questions[question_id]
        answer_text = {label: line["text"] for label, line in answer["lines"].items()}
        original = saved.get("model_parsed", saved.get("parsed"))
        processed, rule_changes = post.apply(original, question, answer_text, rules)
        row = {"answer": answer, "question": question}
        baseline_rows.append({**row, "parsed": original})
        processed_rows.append({**row, "parsed": processed})

        if processed != original:
            labels = list(answer["lines"])
            changes.append({
                "answerId": answer_id,
                "expectedTotal": sum(line["total"] for line in answer["lines"].values()),
                "beforeTotal": _total(original, labels),
                "afterTotal": _total(processed, labels),
                "beforeExact": _total(original, labels) == sum(
                    line["total"] for line in answer["lines"].values()),
                "afterExact": _total(processed, labels) == sum(
                    line["total"] for line in answer["lines"].values()),
                "rules": rule_changes,
            })

    return {
        "runId": run.get("lab_run_id"),
        "datasetVersion": dataset_version,
        "rules": rules,
        "baseline": _summary(baseline_rows),
        "processed": _summary(processed_rows),
        "changes": changes,
    }


def _percent(value: float | None) -> str:
    return "—" if value is None else f"{value:.1%}"


def _print_stats(label: str, stats: dict) -> None:
    print(
        f"{label}: acordo {_percent(stats['exactTotalAgreement'])} "
        f"· por linha {_percent(stats['lineAgreement'])} "
        f"· por ponto {_percent(stats['pointAgreement'])} "
        f"· MAE {stats['meanAbsError']} · bias {stats['bias']} "
        f"· parse failures {stats['parseFailures']}/{stats['results']}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Replay a saved marker run against a local dataset snapshot; no Lab calls."
    )
    parser.add_argument("--run", required=True, type=Path, help="saved runs/<id>.json")
    parser.add_argument("--dataset", required=True, type=Path, help="local dataset snapshot JSON")
    parser.add_argument("--post", default="", help="comma-separated post rules to replay")
    args = parser.parse_args(argv)

    run = json.loads(args.run.read_text(encoding="utf-8"))
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    try:
        result = evaluate(run, dataset, post.parse_rules(args.post))
    except ValueError as exc:
        parser.error(str(exc))

    print(
        f"Offline replay · run {result['runId']} · dataset v{result['datasetVersion']} "
        f"· post {','.join(result['rules']) or 'none'}"
    )
    _print_stats("Baseline", result["baseline"]["overall"])
    _print_stats("Tooling ", result["processed"]["overall"])
    print("Claros/grey: não disponível no snapshot local.")
    if result["changes"]:
        print("Respostas alteradas:")
        for change in result["changes"]:
            print(
                f"  {change['answerId']}: {change['beforeTotal']} → {change['afterTotal']} "
                f"(ref {change['expectedTotal']})"
                + (" ✅" if change["afterExact"] and not change["beforeExact"] else "")
                + (" ❌" if change["beforeExact"] and not change["afterExact"] else "")
            )
            for reason in change["rules"]:
                print(f"    {reason}")
    else:
        print("Nenhuma resposta alterada.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
