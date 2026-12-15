"""Render the recorded check scores; requires matplotlib for this report only."""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    root = Path(__file__).resolve().parent
    with (root / "history.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    rounds = [int(row["round"]) for row in rows]
    candidates = [float(row["check_score"]) if row["check_score"] else float("nan")
                  for row in rows]
    best = [float(row["best_check_score"]) for row in rows]
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(rounds, candidates, "o--", label="Candidate check accuracy", color="#64748b")
    axes.plot(rounds, best, "s-", label="Best retained check accuracy", color="#1d4ed8")
    for round_number, accuracy in zip(rounds, best):
        axes.annotate(f"{accuracy:.0f}%", (round_number, accuracy),
                      xytext=(0, -18), textcoords="offset points", ha="center")
    rejected = [row for row in rows if row["kept"] == "False" and row["check_score"]]
    if rejected:
        axes.scatter([int(row["round"]) for row in rejected],
                     [float(row["check_score"]) for row in rejected],
                     marker="x", color="#b91c1c", label="Rejected proposal", zorder=5)
    axes.set(title="Harbour Equity Research: check accuracy by round",
             xlabel="Optimization round (0 = baseline)", ylabel="Accuracy (%)",
             xticks=rounds, ylim=(0, 105))
    axes.grid(axis="y", alpha=0.2)
    axes.legend(loc="lower right")
    figure.text(0.5, 0.01, "Source: history.csv · 100 check questions · 6 December 2026",
                ha="center", fontsize=9)
    figure.tight_layout(rect=(0, 0.04, 1, 1))
    figure.savefig(root / "check_scores.png", dpi=180)
    plt.close(figure)


if __name__ == "__main__":
    main()
