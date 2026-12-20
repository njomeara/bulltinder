from datetime import date

import pandas as pd
import pytest

from bulltinder import load_herd
from bulltinder.plan import Settings, ai_outcome, make_plan


def test_ai_outcome_one_cycle():
    straws, preg = ai_outcome(3, 0.95, 0.65)
    assert straws == pytest.approx(0.95)
    assert preg == pytest.approx(0.95 * 0.65)


def test_ai_outcome_counts_repeats():
    straws, preg = ai_outcome(9, 0.9, 0.5)
    open1 = 1 - 0.45
    open2 = open1 * (1 - 0.45)
    assert straws == pytest.approx(0.9 * (1 + open1 + open2))
    assert preg == pytest.approx(1 - open2 * (1 - 0.45))


def test_ai_outcome_part_cycle():
    assert ai_outcome(4.5, 1.0, 0.5)[0] == pytest.approx(1 + 0.5 * 0.5)
    assert ai_outcome(0, 0.9, 0.5) == (0.0, pytest.approx(0.0))


def test_plan_selects_to_target(export_dir):
    herd = load_herd(export_dir, breeding_start=date(2027, 4, 20))
    s = Settings(target_heifers=1, cow_start=date(2027, 4, 20), heifer_start=date(2027, 6, 1),
                 exclude_marked_for_cull=True, max_heifer_cd_pct=6.0, max_cow_cd_pct=2.9,
                 min_heifer_bulls=1, exclude_low_availability=False)
    plan = make_plan(herd, s)
    f = plan.females.set_index("jumbo")
    assert f.loc["1001", "decision"] == "not bred"  # marked for culling
    assert f.loc["1001", "exclude_reason"] == "marked for culling"
    dairy = f[f["decision"] == "dairy AI"]
    assert plan.expected_heifers >= 1 - 1e-9 or len(dairy) == 3
    assert list(dairy.index[:1]) == ["2001"]  # highest EBI first
    assert set(plan.team["code"]) == {"FR2537"}  # FR8601 fails calving ease
    # FR2537's sire FR8893 is the sire of 2001 and 1501: half-siblings are blocked.
    assert pd.isna(dairy.loc["2001", "bull"])
    assert "half-brother" in dairy.loc["2001", "mating_note"]
    assert "haplotype 3" in str(f.loc["1002", "mating_note"])


def test_young_heifers_left_out(export_dir):
    herd = load_herd(export_dir, breeding_start=date(2027, 4, 20))
    plan = make_plan(herd, Settings(cow_start=date(2027, 4, 20)))
    f = plan.females.set_index("jumbo")
    assert f.loc["2001", "exclude_reason"].startswith("under 15")


def test_sexed_semen_needs_fewer_females(export_dir):
    herd = load_herd(export_dir, breeding_start=date(2027, 4, 20))
    base = dict(target_heifers=1, cow_start=date(2027, 4, 20), exclude_marked_for_cull=False,
                exclude_low_availability=False)
    conv = make_plan(herd, Settings(**base))
    sexed = make_plan(herd, Settings(**base, cow_sexed=True))
    n = lambda p: (p.females["decision"] == "dairy AI").sum()
    assert n(sexed) < n(conv)
