"""The live-analysis service."""
import pytest

from app import ROOT, execute

DEMO = dict(dataset="demo", limit=1000, hops=12, hours=96, peers=5)

## test that the demo dataset is still the same as when the examples were written
def by_name(result):
    return {m["name"]: (m["flagged"], m["true_positives"]) for m in result["methods"]}


def test_teaching_example():
    r = execute(DEMO)
    # two loops, only one in time order; five accounts scatter then gather
    assert by_name(r) == {"A3 Structural": (6, 3), "A7 Temporal": (3, 3), "A5 joins": (10, 10)}
    assert (r["transfers"], r["cycles"], len(r["rings"])) == (16, 1, 1)
    assert [t["from"] for t in r["rings"][0]["transfers"]] == ["1:A", "2:B", "3:C"]


def test_labels_do_not_change_what_is_flagged():
    head, *rows = (ROOT / "examples/demo_Trans.csv").read_text().splitlines()
    clean = "\n".join([head] + [r[:-1] + "0" for r in rows])
    r = execute({**DEMO, "dataset": "upload", "csv": clean})
    assert by_name(r) == {"A3 Structural": (6, 0), "A7 Temporal": (3, 0), "A5 joins": (10, 0)}
    assert all(m["recall"] is None for m in r["methods"])


@pytest.mark.parametrize("change", [
    dict(limit=0), dict(hops=13), dict(hours=True), dict(peers="5"), dict(dataset="../x"),
    dict(dataset="upload"), dict(dataset="upload", csv="a,b\n1,2")])
def test_bad_requests_are_refused(change):
    with pytest.raises(ValueError):
        execute({**DEMO, **change})
