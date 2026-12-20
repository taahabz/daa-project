"""Step-by-step record of A3 and A4 on a small teaching graph, for the
dashboard replay. Tests check it finds exactly what the real code finds."""

NAMES = "ABCDEF"
# (from, to, hour). A-B-C goes round in time order; A-D-E does not, whichever
# transfer you start from.
EDGES = [(0, 1, 1), (1, 2, 5), (2, 0, 9), (0, 3, 30), (3, 4, 20), (4, 0, 12),
         (1, 5, 3), (2, 3, 60)]


def trace(method, L=4, w=24, edges=EDGES, n=len(NAMES)):
    """Returns (steps, cycles as lists of edge ids)."""
    out = [sorted((e for e in range(len(edges)) if edges[e][0] == v),
                  key=lambda e: (edges[e][2], e)) for v in range(n)]
    steps, cycles = [], []

    def note(path, edge, kind, text):
        steps.append({"path": list(path), "edge": edge, "kind": kind, "text": text,
                      "found": len(cycles)})

    def hop(e):
        u, v, t = edges[e]
        return f"{NAMES[u]}→{NAMES[v]} (hour {t})"

    def extend(path, on, s, v, last, end):
        for e in out[v]:
            _, x, t = edges[e]
            if method == "A4" and t <= last:
                continue  # skipped by binary search, so it costs nothing
            if method == "A4" and t > end:
                note(path, e, "reject", f"{hop(e)} is outside the {w}-hour window. Stop here.")
                break
            if x == s:
                cycles.append(path + [e])
                note(path + [e], e, "found", f"{hop(e)} returns to {NAMES[s]}: loop found.")
            elif x in on:
                note(path, e, "reject", f"{hop(e)} revisits {NAMES[x]}. Skip.")
            elif method == "A3" and x < s:
                note(path, e, "reject", f"{NAMES[x]} comes before start {NAMES[s]}. Skip.")
            elif len(on) < L:
                note(path + [e], e, "extend", f"Follow {hop(e)}.")
                extend(path + [e], on + [x], s, x, t, end)
            else:
                note(path, e, "reject", f"{hop(e)} would exceed {L} hops. Skip.")

    if method == "A4":
        for e in sorted(range(len(edges)), key=lambda e: (edges[e][2], e)):
            s, v, t = edges[e]
            note([e], e, "start", f"Start from {hop(e)}. Only later transfers count.")
            extend([e], [s, v], s, v, t, t + w)
    else:
        for s in range(n):
            if out[s]:
                note([], None, "start", f"Start from account {NAMES[s]}, ignoring time.")
            extend([], [s], s, s, None, None)
    return steps, cycles
