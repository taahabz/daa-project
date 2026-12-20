# Fixes to the proposal

Problems found in the `.docx`. The `docs/` files already use the corrected versions. The `.docx` itself has not been changed.

## Errors

**1. The pipeline figure would break the fan detector.**
It runs the SCC filter before *both* detectors. An account that only scatters money may be on no loop, so the filter would delete it before A5 sees it. The text in "How it works" is right ("dropped from the cycle search"); the figure and the sentence under it are not.
*Fix:* redraw so A5 takes the full graph.

**2. The A4 pseudocode allows one hop too many.**
`path` holds edges and extends while `len(path) < L`, so it can reach L edges and then close with one more. Run as written with L = 3, it returned a 4-hop ring.
*Fix:* extend only while `len(path) < L - 1`, or store vertices as in [DESIGN.md](DESIGN.md).

**3. RQ1 asks for something that cannot really happen.**
It asks for higher precision "at the same recall". Every temporal cycle is also a structural cycle, so at the same L, A4's recall can equal A3's at best.
*Fix:* "Does it raise precision, and how much recall does it cost?"

**4. "A1 to A4 must return exactly the same set of cycles" is wrong.**
A1 returns components, A2 all cycles, A3 short ones and A4 time-ordered ones.
*Fix:* each is checked against its own brute-force version.

**5. Brute force at n ≤ 10 is too slow.**
That is about 9.9 million permutations per graph, over hundreds of graphs.
*Fix:* n ≤ 6.

## Gaps

**6. A3 vs A4 changes two things at once.** A4 adds both a window and an order, so a win would not show that *order* matters, which is the central claim.
*Fix:* add the control A3w, which has the window but not the order.

**7. Short slices do not keep patterns intact.** The smallest ones probably span under an hour.
*Fix:* use slices for speed only, and measure accuracy on the full file.

**8. Tied timestamps are not addressed.** With strict ordering, a ring with two transfers at the same recorded time is missed.
*Fix:* count ties in the data, then decide.

**9. `tracemalloc` would distort the timings.**
*Fix:* measure memory in separate runs.

**10. The recursive pseudocode will crash in Python on large graphs.**
*Fix:* keep it in the report for clarity and note that the code is iterative.

**11. The precision-recall curve has no score to vary.**
*Fix:* say that each point is a parameter setting.

**12. Currency conversion is not needed for detection.** None of the detectors uses amounts.
*Fix:* show original amounts and currencies, and drop the conversion step.

## Found in the real data

**13. The example settings are too small.** The proposal suggests a 72-hour window and L from 2 to 6. Of HI-Small's 54 labelled cycles, only 23 fit those limits and run forward in time. With 96 hours and 12 hops, 49 fit.
*Fix:* search up to 12 hops and 7 days.

**14. Not every labelled cycle runs forward in time.** Five of the 54 do not, from any starting point.
*Fix:* say that the temporal rule gives these up by design.

**15. Much of the laundering is in no listed pattern.** The patterns file covers 3,209 of HI-Small's 5,177 laundering transfers (62%).
*Fix:* report recall over listed transfers as well.

## Check before submitting

- The sources behind the dataset sizes and the 0.1% laundering rate. We can replace both with our own counts.
- That each reference opens and says what we cite it for, especially the 2026 BlazingAML preprint.
