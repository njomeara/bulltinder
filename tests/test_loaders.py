from datetime import date

import pandas as pd
import pytest

from bulltinder import load_herd
from bulltinder import loaders as L
from bulltinder.io import clean_header, normalise_tag, snake, split_id_and_breed


@pytest.mark.parametrize("raw, expected", [
    (372213620441219, "IE213620441219"),
    ("372213620441219", "IE213620441219"),
    ("IE301096721078", "IE301096721078"),
    ("ie 301096721078", "IE301096721078"),
    ("FR4103", "FR4103"),
    ("FJM", "FJM"),
    (None, None),
])
def test_normalise_tag(raw, expected):
    assert normalise_tag(raw) == expected


def test_header_helpers():
    assert clean_header("Last <br> Calving Date") == "Last Calving Date"
    assert snake("Dairy Heifer CD% Rel (%)") == "dairy_heifer_cd_pct_rel_pct"
    assert split_id_and_breed("372213620471881        SIX") == ("IE213620471881", "SIX")
    assert split_id_and_breed("FR4103      FR") == ("FR4103", "FR")


def test_ebi_profile(export_dir):
    df = L.load_ebi_profile(export_dir / "EBI_Profile_2026-12-20.xlsx")
    assert len(df) == 4
    row = df.set_index("jumbo").loc["1002"]
    assert row["animal_id"] == "IE213620451002"
    assert row["dam_id"] == "IE213620441001"
    assert row["ebi"] == 250
    assert row["fert_sub"] == 100
    assert bool(row["genotyped"])


def test_cow_profile_br_headers(export_dir):
    df = L.load_cow_profile(export_dir / "C.O.W._(Cows_Own_Worth)_Profile_2026-12-20.xlsx")
    assert {"cow_value", "last_calving", "marked_for_cull"} <= set(df.columns)
    assert df.set_index("jumbo").loc["1001", "marked_for_cull"]


def test_current_milk_two_blocks(export_dir):
    df = L.load_current_milk_recording(export_dir / "Current_Milk_Recording_2026-12-20.xlsx")
    row = df.set_index("jumbo").loc["1001"]
    assert row["milk_kg_to_date"] == 6000
    assert row["milk_kg_305d"] == 7000
    assert row["fp_kg_305d"] == 553


def test_scc_long_table(export_dir):
    summary, tests = L.load_scc(export_dir / "Milk_Recording_SCC_2026-12-20.xlsx")
    assert len(summary) == 2
    assert len(tests) == 3  # blank cells dropped
    assert tests["test_date"].min() == pd.Timestamp("2026-09-17")


def test_genomic_panels_merge(export_dir):
    geno = L.load_genomic_panels({
        "lethal": export_dir / "Genomic_Herd_Profile_2026-12-20_lethal.xlsx",
        "milk": export_dir / "Genomic_Herd_Profile_2026-12-20_milk.xlsx",
    })
    g = geno.set_index("animal_id")
    assert pd.isna(g.loc["IE213620441001", "holstein_haplotype_3"])  # NO RESULT
    assert g.loc["IE213620451002", "recessive_carrier_of"] == "holstein_haplotype_3"
    assert g.loc["IE213620462001", "kappa_casein_b"] == 2


def test_dairy_bulls_drop_footer(export_dir):
    df = L.load_dairy_bulls(export_dir / "ICBF_Dairy_Active_Bull_List__2026-12-20.xlsx")
    assert list(df["code"]) == ["FR2537", "FR8601"]
    assert df.loc[0, "heifer_cd_pct"] == 5.5
    assert df.loc[1, "calving_sub"] == 0  # stored as text "0" in the export
    assert df.loc[0, "gene_ireland"] and not df.loc[1, "gene_ireland"]


def test_beef_bulls(export_dir):
    df = L.load_beef_bulls(export_dir / "ICBF_Beef_Active_Bull_List_2026-12-20.xlsx")
    assert df.loc[0, "code"] == "AA2603"
    assert df.loc[0, "dbi"] == 225
    assert df.loc[0, "gestation_days"] == -4.8


def test_load_herd(export_dir):
    herd = load_herd(export_dir, breeding_start=date(2027, 4, 20))
    f = herd.females.set_index("jumbo")
    assert len(f) == 4  # stock bull and males excluded
    assert f.loc["2001", "mating_group"] == "maiden_heifer"
    assert f.loc["1501", "mating_group"] == "first_calver"
    assert f.loc["1001", "mating_group"] == "cow"
    assert f.loc["1001", "marked_for_cull"]
    assert f.loc["1002", "dam_jumbo"] == "1001"
    assert f.loc["1002", "mgs"] == "FJM"  # filled from the dam's sire
    assert f.loc["1001", "scc_tests_over_200"] == 1
    assert f.loc["1001", "milk_kg_305d"] == 7000
    assert len(herd.dairy_bulls) == 2 and len(herd.beef_bulls) == 1
    assert "Females to breed: 4" in herd.summary()


def test_missing_required(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_herd(tmp_path)
