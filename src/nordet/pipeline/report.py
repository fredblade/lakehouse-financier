"""Run report: what was read, rejected, merged, and whether the counts reconcile."""

from __future__ import annotations

import json
from pathlib import Path


def reconciles(stats: dict) -> bool:
    return stats["read"] == stats["rejected"] + stats["duplicates"] + stats["inserted"] + stats["updated"]


def write_run_report(folder: str, batch_id: str, silver: dict, gold: dict) -> Path:
    report = {
        "batch_id": batch_id,
        "reconciled": all(reconciles(stats) for stats in silver.values()),
        "silver": silver,
        "gold_row_counts": gold,
    }
    target = Path(folder)
    target.mkdir(parents=True, exist_ok=True)
    (target / f"run_{batch_id}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        f"# Rapport de chargement {batch_id}",
        "",
        f"Réconciliation : {'OK' if report['reconciled'] else 'ÉCART'} "
        "(lus = rejetés + doublons + insérés + mis à jour)",
        "",
        "| Entité | Lus | Rejetés | Doublons | Insérés | Mis à jour |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for entity, s in silver.items():
        lines.append(
            f"| {entity} | {s['read']} | {s['rejected']} | {s['duplicates']} | {s['inserted']} "
            f"| {s['updated']} |"
        )
    lines += ["", "## Motifs de quarantaine", "", "| Entité | Motif | Lignes |", "|---|---|---:|"]
    for entity, s in silver.items():
        lines += [f"| {entity} | {reason} | {n} |" for reason, n in s["rejected_by_reason"].items()]
    late = silver.get("transactions", {}).get("late", 0)
    lines += ["", f"Transactions arrivées en retard et acceptées : {late}", ""]
    markdown = target / f"run_{batch_id}.md"
    markdown.write_text("\n".join(lines), encoding="utf-8")

    if not report["reconciled"]:
        raise RuntimeError(f"Batch {batch_id}: row counts do not reconcile, see {markdown}")
    return markdown
