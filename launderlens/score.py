"""Detection metrics. A detection is a set of flagged transfer ids."""

## following is a bit of a hack to avoid circular imports, but it works because score.py is only used by app.py
def transaction_scores(flagged, label, attempts):
    """Precision, recall and F1 against Is Laundering, plus recall over the
    laundering transfers that the patterns file lists."""
    total = int(label.sum())
    listed = {e for _, eids in attempts for e in eids}
    hit = sum(1 for e in flagged if label[e])
    p = hit / len(flagged) if flagged else None  # undefined when nothing is flagged
    r = hit / total if total else None
    return {"flagged": len(flagged), "true_positives": hit, "precision": p, "recall": r,
            "f1": 2 * p * r / (p + r) if p and r else 0.0,
            "pattern_recall": len(listed & flagged) / len(listed) if listed else None}


def attempts_caught(flagged, attempts):
    """{type: [caught, total]}. Caught = at least half the transfers flagged."""
    out = {}
    for kind, eids in attempts:
        c = out.setdefault(kind, [0, 0])
        c[1] += 1
        c[0] += bool(eids) and 2 * sum(e in flagged for e in eids) >= len(eids)
    return dict(sorted(out.items()))
