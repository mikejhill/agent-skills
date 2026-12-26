import json

from evalkit import results


def case(cid="s/c", score=1.0, regress=None, err_w=0, err_wo=0, wo=0.0, kind="outcome"):
    return {"id": cid, "kind": kind, "score_with": score, "score_without": wo, "errors_with": err_w,
            "errors_without": err_wo, "fired_rate": 1.0, "tokens_with": 100, "tokens_without": 50,
            "uncached_with": 10, "delta": None if wo is None else score - wo, "regressions": regress or [],
            "arms": {"with": [{}], "without": [{}]}, "passed": score is not None and score >= 0.8}


def test_update_skips_regressions_and_errors(tmp_path):
    p = tmp_path / "b.json"
    assert results.update_baseline(p, "m1", "1.0", "full", [case()], True) == 1
    n = results.update_baseline(p, "m1", "1.0", "full",
                                [case(score=0.1, regress=["score 1.00 -> 0.10"]), case(err_wo=1)], True)
    assert n == 0
    assert json.loads(p.read_text())["models"]["m1"]["cases"]["s/c"]["full"]["score"] == 1.0


def test_models_are_kept_apart(tmp_path):
    p = tmp_path / "b.json"
    results.update_baseline(p, "m1", "1", "full", [case()], True)
    results.update_baseline(p, "m2", "1", "full", [case(score=0.5)], True, accept=True)
    data = results.load_baseline(p)
    assert set(data["models"]) == {"m1", "m2"}
    assert results.compare(case(score=0.2), data, "m1", "full")
    assert not results.compare(case(score=0.2), data, "m3", "full")


def test_setups_are_kept_apart(tmp_path):
    p = tmp_path / "b.json"
    results.update_baseline(p, "m", "1", "full", [case()], True)  # recorded before efforts were
    assert results.compare(case(score=0.2), results.at_setup(results.load_baseline(p), None), "m", "full")
    assert not results.compare(case(score=0.2), results.at_setup(results.load_baseline(p), {"effort": "low"}), "m", "full")
    # A lower but passing score replaces an entry it cannot be compared with, and then holds.
    assert results.update_baseline(p, "m", "1", "full", [case(score=0.9)], True, setup={"effort": "low"}) == 1
    assert results.update_baseline(p, "m", "1", "full", [case(score=0.85)], True, setup={"effort": "low"}) == 0
    data = results.load_baseline(p)
    assert results.compare(case(score=0.2), results.at_setup(data, {"effort": "low"}), "m", "full")
    assert not results.compare(case(score=0.2), results.at_setup(data, {"effort": "high"}), "m", "full")


def test_failing_or_lower_scores_need_accept(tmp_path):
    p = tmp_path / "b.json"
    assert results.update_baseline(p, "m", "1", "full", [case(score=0.0)], True) == 0
    assert results.update_baseline(p, "m", "1", "full", [case(score=1.0)], True) == 1
    assert results.update_baseline(p, "m", "1", "full", [case(score=0.9)], True) == 0
    assert results.update_baseline(p, "m", "1", "full", [case(score=0.9)], True, accept=True) == 1
    assert results.load_baseline(p)["models"]["m"]["cases"]["s/c"]["full"]["score"] == 0.9


def test_nothing_to_write_leaves_no_file(tmp_path):
    p = tmp_path / "b.json"
    assert results.update_baseline(p, "m", "1", "full", [case(err_w=1)], True) == 0
    assert not p.exists()


def test_schema1_is_read(tmp_path):
    p = tmp_path / "b.json"
    p.write_text(json.dumps({"model": "m", "cases": {"s/c": {"full": {"score": 1.0}}}}))
    assert results.in_baseline(case(), results.load_baseline(p), "m", "full")


def test_accept_overrides_regression_and_tokens_are_kept(tmp_path):
    p = tmp_path / "b.json"
    results.update_baseline(p, "m", "1", "full", [case()], True)
    c = case(score=0.5, regress=["score 1.00 -> 0.50"])
    c["tokens_with"] = None
    assert results.update_baseline(p, "m", "1", "full", [c], True) == 0
    assert results.update_baseline(p, "m", "1", "full", [c], True, accept=True) == 1
    entry = results.load_baseline(p)["models"]["m"]["cases"]["s/c"]["full"]
    assert entry["score"] == 0.5 and entry["tokens"] == 100


def test_known_weakness_needs_a_weak_baseline(tmp_path):
    p = tmp_path / "b.json"
    results.update_baseline(p, "m", "1", "full", [case()], True)
    base = results.load_baseline(p)
    assert not results.known_weakness(case(score=0.67), base, "m", "full", 0.8)
    results.update_baseline(p, "m", "1", "full", [case(score=0.67)], True, accept=True)
    assert results.known_weakness(case(score=0.67), results.load_baseline(p), "m", "full", 0.8)


def test_fired_rate_cannot_ratchet_down(tmp_path):
    p = tmp_path / "b.json"
    results.update_baseline(p, "m", "1", "full", [case()], True)
    c = case()
    c["fired_rate"] = 0.67
    assert results.update_baseline(p, "m", "1", "full", [c], True) == 0


def test_trigger_cases_need_no_without_arm(tmp_path):
    p = tmp_path / "b.json"
    c = dict(case(kind="trigger", wo=None), errors_without=0, tokens_without=None, arms={"with": [{}]})
    assert results.update_baseline(p, "m1", "1.0", "full", [c], True) == 1
    entry = json.loads(p.read_text())["models"]["m1"]["cases"]["s/c"]["full"]
    assert "delta" not in entry
    assert results.arms_for("trigger", True) == ("with",)
    assert results.arms_for("outcome", True) == ("with", "without")
    assert results.arms_for("outcome", False) == ("with",)


def test_a_baseline_from_another_install_location_is_not_compared(tmp_path):
    p = tmp_path / "b.json"
    home = {"effort": "low", "install": "home"}
    results.update_baseline(p, "m", "1", "full", [case()], True, setup={"effort": "low"})  # before it was recorded
    assert not results.compare(case(score=0.2), results.at_setup(results.load_baseline(p), home), "m", "full")
    assert results.update_baseline(p, "m", "1", "full", [case(score=0.85)], True, setup=home) == 1
    entry = results.load_baseline(p)["models"]["m"]["cases"][case()["id"]]["full"]
    assert (entry["effort"], entry["install"]) == ("low", "home")
    assert results.compare(case(score=0.2), results.at_setup(results.load_baseline(p), home), "m", "full")
