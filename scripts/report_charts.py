"""Charts for docs/apresentacao/ from the saved runs (runs/*.json).

    python3 scripts/report_charts.py   # system Python with matplotlib (not in .venv: harness stays stdlib-only)

Static PNGs (for the PDF). Palette: the dataviz reference instance (light mode):
categorical blue / orange / aqua in fixed order, diverging blue <-> red, gray for references.
"""

from __future__ import annotations

import json
import statistics as st
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"
OUT = ROOT / "docs" / "apresentacao" / "img"

S1, S2, S3 = "#257de0", "#f47230", "#00b894"   # categorical slots 1-3
NEG, POS, MID = "#1b64be", "#ec4647", "#bdbdbd"  # diverging poles + neutral
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID,
    "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "figure.dpi": 160, "savefig.bbox": "tight",
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlecolor": TEXT,
    "axes.titlelocation": "left", "legend.frameon": False,
})


def load(i: int) -> dict | None:
    f = RUNS / f"{i:04d}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def overall(rec: dict) -> dict:
    return (rec.get("score") or {}).get("overall") or {}


def no_scheme_run() -> dict | None:
    """Latest closed run made with scheme=off (the 'sem scheme' run)."""
    for f in sorted(RUNS.glob("*.json"), reverse=True):
        rec = json.loads(f.read_text(encoding="utf-8"))
        if rec["profile"].get("scheme") == "off" and rec.get("score"):
            return rec
    return None


def pct_labels(ax, bars, values, fmt="{:.0f}%"):
    for b, v in zip(bars, values):
        if v is None:
            continue
        ax.annotate(fmt.format(v), (b.get_x() + b.get_width() / 2, b.get_height()),
                    xytext=(0, 3), textcoords="offset points", ha="center",
                    va="bottom", fontsize=8, color=TEXT)


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name)
    plt.close(fig)
    print("  ", OUT / name)


# old SQLite-era run (lab 5), not in runs/: numbers from data/tutor.db scores
OLD = {5: {"exactTotalAgreement": 0.55, "bias": -1.2, "label": "5\nqwen 9b\nn=20"}}


def chart_evolution(ns):
    steps = [(5, None), (9, "9\ngemma\nn=12"), (10, "10\n+rules\n(prompt)"), (11, "11\n+post\n(replay 9)"),
             (13, "13\nn=60\ntemp 0"), (16, "16\npoints"), (34, "34\n+a1check\n+subst"),
             (35, "35\nstatements")]
    labels, vals, colors = [], [], []
    for i, lab in steps:
        if i in OLD:
            labels.append(OLD[i]["label"]); vals.append(OLD[i]["exactTotalAgreement"] * 100)
        else:
            labels.append(lab); vals.append(overall(load(i))["exactTotalAgreement"] * 100)
        colors.append(S1)
    if ns:
        labels.append(f"{ns['lab_run_id']}\nsem\nscheme"); vals.append(overall(ns)["exactTotalAgreement"] * 100)
        colors.append(S2)
    fig, ax = plt.subplots(figsize=(9, 3.8))
    bars = ax.bar(range(len(vals)), vals, color=colors, width=0.62)
    pct_labels(ax, bars, vals)
    ax.hlines(39, -0.6, len(vals) - 0.5, color=TEXT2, lw=1, ls="--")
    ax.set_xlim(-0.6, len(vals) + 0.9)
    ax.text(len(vals) - 0.45, 39, "sempre nota\ncheia: 39%", ha="left", va="center", fontsize=8, color=TEXT2)
    ax.set_xticks(range(len(vals)), labels, fontsize=8)
    ax.set_ylim(0, 105); ax.set_ylabel("acordo total com a referência (%)")
    ax.set_title("Evolução do acordo total, run a run")
    ax.axvspan(3.5, 7.5 + (0 if not ns else 0), color="#f5f5f5", zorder=0)
    ax.text(5.5, 100, "n = 60 (split open inteiro)", ha="center", fontsize=8, color=TEXT2)
    ax.text(1.5, 100, "n = 12–20", ha="center", fontsize=8, color=TEXT2)
    save(fig, "evolucao.png")


def chart_bias(ns):
    ids = [5, 9, 10, 11, 13, 16, 34, 35]
    vals = [OLD[5]["bias"]] + [overall(load(i))["bias"] for i in ids[1:]]
    labels = [str(i) for i in ids]
    if ns:
        ids.append(ns["lab_run_id"]); vals.append(overall(ns)["bias"]); labels.append(f"{ns['lab_run_id']}\nsem scheme")
    fig, ax = plt.subplots(figsize=(9, 3.2))
    bars = ax.bar(range(len(vals)), vals, color=[NEG if v < 0 else POS for v in vals], width=0.62)
    for b, v in zip(bars, vals):
        ax.annotate(f"{v:+.2f}", (b.get_x() + b.get_width() / 2, v), xytext=(0, 3 if v >= 0 else -11),
                    textcoords="offset points", ha="center", fontsize=8, color=TEXT)
    ax.axhline(0, color=TEXT2, lw=1)
    ax.set_xticks(range(len(vals)), labels, fontsize=8)
    ax.set_ylabel("bias (marks)")
    ax.set_title("Bias: de severo demais (−) para generoso (+) e de volta a ~0")
    ax.text(0.99, 0.04, "azul = severo · vermelho = generoso", transform=ax.transAxes,
            ha="right", va="bottom", fontsize=8, color=TEXT2)
    ax.set_ylim(min(vals) - 0.3, max(vals) + 0.3)
    save(fig, "bias.png")


def chart_ablation():
    steps = ["sem post", "numeric", "implied", "sum", "numeric+\nimplied+sum", "+a1check", "+subst", "+vírgula\ndecimal"]
    compact = [17, 18, 19, 20, 21, 28, 29, 33]
    points = [22, 23, 24, 25, 26, 31, 32, 34]
    c = [overall(load(i))["exactTotalAgreement"] * 100 for i in compact]
    p = [overall(load(i))["exactTotalAgreement"] * 100 for i in points]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    w, x = 0.36, range(len(steps))
    b1 = ax.bar([i - w / 2 - 0.01 for i in x], c, w, color=S1, label="marker-compact (saídas da run 13)")
    b2 = ax.bar([i + w / 2 + 0.01 for i in x], p, w, color=S2, label="marker-points (saídas da run 16)")
    pct_labels(ax, b1, c); pct_labels(ax, b2, p)
    ax.axvspan(-0.5, 3.5, color="#f5f5f5", zorder=0)
    ax.text(1.5, 92, "cada regra sozinha", ha="center", fontsize=8, color=TEXT2)
    ax.text(5.5, 92, "regras somadas, em ordem", ha="center", fontsize=8, color=TEXT2)
    ax.set_xticks(list(x), steps, fontsize=8)
    ax.set_ylim(50, 96); ax.set_ylabel("acordo total (%)")
    ax.set_title("Pós-processamento: mesmas saídas do modelo, só muda a regra (replay, n = 60)")
    ax.legend(loc="upper center", ncol=2, fontsize=8, bbox_to_anchor=(0.5, -0.2))
    save(fig, "ablacao_post.png")


QNAMES = {"dens-001": "dens-001\ncálculo 3", "dens-002": "dens-002\ncálculo 3 +\nmétodo 4",
          "dens-003": "dens-003\ncálculo 3", "therm-001": "therm-001\nexplicar 3",
          "therm-002": "therm-002\ndescrever 3", "therm-003": "therm-003\nexplicar 2"}


def chart_by_question(ns):
    series = [(load(13), "run 13 (início, n=60)", S1), (load(35), "run 35 (melhor: scheme + post)", S2)]
    if ns:
        series = [(ns, f"run {ns['lab_run_id']}: sem scheme", S1),
                  (load(38), "run 38: com scheme, sem post", S2),
                  (load(35), "run 35: com scheme + post", S3)]
    qs = list(QNAMES)
    fig, ax = plt.subplots(figsize=(9, 3.8))
    w = 0.8 / len(series)
    for k, (rec, label, color) in enumerate(series):
        bq = rec["score"]["byQuestion"]
        vals = [bq[q]["exactTotalAgreement"] * 100 for q in qs]
        bars = ax.bar([i - 0.4 + w * (k + 0.5) for i in range(len(qs))], [v + 0.0 for v in vals],
                      w - 0.03, color=color, label=label)
        pct_labels(ax, bars, vals)
    ax.set_xticks(range(len(qs)), [QNAMES[q] for q in qs], fontsize=8)
    ax.set_ylim(0, 112); ax.set_ylabel("acordo total (%), n = 10 por questão")
    ax.set_title("Acordo por questão")
    ax.legend(loc="upper center", ncol=3, fontsize=8, bbox_to_anchor=(0.5, -0.28))
    save(fig, "por_questao.png")


def chart_clear_grey(ns):
    series = [(load(13), "run 13\n(início)"), (load(35), "run 35\nscheme + post")] + (
        [(load(38), "run 38\nscheme, sem post"), (ns, f"run {ns['lab_run_id']}\nsem scheme")] if ns else [])
    clear = [r["score"]["clearCases"]["exactTotalAgreement"] * 100 for r, _ in series]
    grey = [r["score"]["greyCases"]["exactTotalAgreement"] * 100 for r, _ in series]
    fig, ax = plt.subplots(figsize=(7, 3.4))
    w, x = 0.36, range(len(series))
    b1 = ax.bar([i - w / 2 - 0.01 for i in x], clear, w, color=S1, label="clear (n = 38)")
    b2 = ax.bar([i + w / 2 + 0.01 for i in x], grey, w, color=S2, label="grey (n = 22, discutíveis)")
    pct_labels(ax, b1, clear); pct_labels(ax, b2, grey)
    ax.set_xticks(list(x), [l for _, l in series], fontsize=9)
    ax.set_ylabel("acordo total (%)")
    ax.set_ylim(0, 118)
    ax.set_title("Casos claros vs. casos grey")
    ax.legend(loc="upper right", ncol=2, fontsize=8)
    save(fig, "clear_grey.png")


def chart_tags():
    bt = load(35)["score"]["byTag"]
    items = sorted(((v["exactTotalAgreement"] * 100, k, v["results"]) for k, v in bt.items()
                    if v["results"] >= 2), reverse=True)
    fig, ax = plt.subplots(figsize=(8, 0.32 * len(items) + 1))
    y = range(len(items))
    vals = [v for v, _, _ in items]
    ax.barh(list(y), vals, color=[S1 if v >= 80 else S2 for v in vals], height=0.62)
    for i, (v, k, n) in enumerate(items):
        ax.text(v + 1, i, f"{v:.0f}%  (n={n})", va="center", fontsize=8, color=TEXT)
    ax.set_yticks(list(y), [k for _, k, _ in items], fontsize=8)
    ax.invert_yaxis(); ax.set_xlim(0, 118)
    ax.grid(axis="x"); ax.grid(axis="y", visible=False)
    ax.set_xlabel("acordo total (%)")
    ax.set_title("Run 35 por tipo de resposta (tags do Lab, n ≥ 2)")
    ax.text(1.0, -0.6 / len(items) * 4, "laranja = abaixo de 80%", transform=ax.transAxes,
            ha="right", fontsize=8, color=TEXT2)
    save(fig, "por_tag.png")


def chart_errors(ns):
    series = [(load(13), "run 13", S1), (load(35), "run 35", S2)] + ([(ns, "sem scheme", S3)] if ns else [])
    buckets = [h["bucket"] for h in load(35)["score"]["errorHistogram"] if h["bucket"] != "parse failed"]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    w = 0.8 / len(series)
    for k, (rec, label, color) in enumerate(series):
        h = {b["bucket"]: b["count"] for b in rec["score"]["errorHistogram"]}
        vals = [h.get(b, 0) for b in buckets]
        bars = ax.bar([i - 0.4 + w * (k + 0.5) for i in range(len(buckets))], vals, w - 0.03,
                      color=color, label=label)
        pct_labels(ax, bars, vals, fmt="{:d}")
    ax.set_xticks(range(len(buckets)), buckets)
    ax.set_xlabel("nota do harness − referência (marks)"); ax.set_ylabel("respostas (de 60)")
    ax.set_title("Distribuição do erro: o centro (0) cresce, a cauda generosa (+) encolhe")
    ax.legend(fontsize=8)
    save(fig, "erro_hist.png")


def chart_speed():
    def p50(i):
        rec = load(i)
        return st.median(a["metrics"]["total_ms"] for a in rec["answers"]
                         if a["metrics"].get("total_ms") and a["metrics"].get("gen_tokens")) / 1000
    rows = [("qwen3.5:9b · think on (run 406)", 290), ("gemma4:e4b · think on (run 36)", p50(36)),
            ("qwen3.5:9b · think off (run 7)", p50(7)), ("gemma4:e4b · think off (run 35)", p50(35))]
    fig, ax = plt.subplots(figsize=(8, 2.4))
    vals = [v for _, v in rows]
    ax.barh(range(len(rows)), vals, color=[S2, S2, S1, S1], height=0.6)
    for i, v in enumerate(vals):
        ax.text(v + 3, i, f"{v:.0f} s", va="center", fontsize=8, color=TEXT)
    ax.set_yticks(range(len(rows)), [r for r, _ in rows], fontsize=8)
    ax.grid(axis="x"); ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 330); ax.set_xlabel("segundos por resposta (mediana, modelo quente)")
    ax.set_title("Velocidade no laptop (MX250, 2 GB VRAM)")
    save(fig, "velocidade.png")


def chart_scheme_effect(ns):
    """What each piece adds, same model (gemma4:e4b, temp 0, n = 60)."""
    if not ns:
        return
    rows = [("sempre nota cheia", 39.0, MID),
            (f"sem mark scheme (run {ns['lab_run_id']})", overall(ns)["exactTotalAgreement"] * 100, S1),
            ("com scheme, sem post (run 38)", overall(load(38))["exactTotalAgreement"] * 100, S1),
            ("com scheme + post (run 35)", overall(load(35))["exactTotalAgreement"] * 100, S2)]
    fig, ax = plt.subplots(figsize=(8, 2.6))
    vals = [v for _, v, _ in rows]
    ax.barh(range(len(rows)), vals, color=[c for _, _, c in rows], height=0.6)
    for i, v in enumerate(vals):
        txt = f"{v:.0f}%" if i == 0 else f"{v:.0f}%   (+{v - vals[i - 1]:.0f} pp)"
        ax.text(v + 1, i, txt, va="center", fontsize=8.5, color=TEXT)
    ax.set_yticks(range(len(rows)), [r for r, _, _ in rows], fontsize=8.5)
    ax.invert_yaxis(); ax.set_xlim(0, 105)
    ax.grid(axis="x"); ax.grid(axis="y", visible=False)
    ax.set_xlabel("acordo total (%), n = 60")
    ax.set_title("Quanto vale cada peça (mesmo modelo, mesmas 60 respostas)")
    save(fig, "efeito_scheme.png")


def main():
    ns = no_scheme_run()
    print("sem scheme:", ns["lab_run_id"] if ns else "ainda não fechada")
    chart_evolution(ns); chart_bias(ns); chart_ablation(); chart_by_question(ns)
    chart_clear_grey(ns); chart_tags(); chart_errors(ns); chart_speed(); chart_scheme_effect(ns)


if __name__ == "__main__":
    main()
