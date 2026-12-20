"""A1. Tarjan's strongly connected components, O(n + m), iterative."""
import numpy as np


def tarjan(n, ptr, adj):
    """Return comp, where comp[v] is the component number of vertex v."""
    index = [-1] * n
    low = [0] * n
    comp = [-1] * n  # also serves as "no longer on the stack"
    stack, count, ncomp = [], 0, 0
    nxt = ptr[:n]  # next outgoing edge to look at, per vertex

    for root in range(n):
        if index[root] != -1:
            continue
        index[root] = low[root] = count
        count += 1
        stack.append(root)
        call = [root]
        while call:
            v = call[-1]
            if nxt[v] < ptr[v + 1]:
                w = adj[nxt[v]]
                nxt[v] += 1
                if index[w] == -1:
                    index[w] = low[w] = count
                    count += 1
                    stack.append(w)
                    call.append(w)
                elif comp[w] == -1 and index[w] < low[v]:
                    low[v] = index[w]
            else:
                call.pop()
                if call and low[v] < low[call[-1]]:
                    low[call[-1]] = low[v]
                if low[v] == index[v]:
                    while True:
                        w = stack.pop()
                        comp[w] = ncomp
                        if w == v:
                            break
                    ncomp += 1
    return comp


def scc_filter(g):
    """Keep only transfers whose two ends share an SCC. No cycle can be lost,
    because a cycle never leaves its component. Self-loops are dropped too."""
    ptr, adj = g.simple()
    comp = np.array(tarjan(g.n, ptr, adj), dtype=np.int64)
    return g.keep((comp[g._src] == comp[g._dst]) & (g._src != g._dst))
