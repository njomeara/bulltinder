"""Assemble the HerdPlus exports into one clean data model.

>>> herd = load_herd("C:/Users/me/OneDrive/Claude/bulltinder")
>>> herd.females        # one row per cow or heifer to be bred
>>> herd.dairy_bulls    # ICBF Dairy Active Bull List
>>> herd.beef_bulls     # ICBF Beef Active Bull List
>>> herd.issues         # data-quality notes found while joining
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from . import loaders as L

# Filename patterns for each export. HerdPlus appends the export date, so
# match on the start of the name. Newest file wins if there are several.
EXPORT_PATTERNS = {
    "ebi": r"^EBI_Profile",
    "pedigree": r"^Pedigree_Herd_Profile",
    "cow": r"^C\.O\.W\.",
    "current_milk": r"^Current_Milk_Recording",
    "lifetime_milk": r"^Lifetime_Milk_Recording",
    "scc": r"^Milk_Recording_SCC",
    "genomic_lethal": r"^Genomic_Herd_Profile.*lethal",
    "genomic_milk": r"^Genomic_Herd_Profile.*milk",
    "genomic_myostatin": r"^Genomic_Herd_Profile.*myostatin",
    "genomic_unwanted": r"^Genomic_Herd_Profile.*unwanted",
    "parentage": r"^Genomic_Parentage",
    "dairy_bulls": r"^ICBF_Dairy_Active_Bull_List",
    "beef_bulls": r"^ICBF_Beef_Active_Bull_List",
    "kpi": r"^All_KPI_Data",
    "coop": r"^Milk_Production",
}

REQUIRED = ("ebi", "pedigree", "dairy_bulls")


def find_exports(folder: str | Path) -> dict[str, Path]:
    """Map each known export to its newest file in ``folder``."""
    folder = Path(folder)
    found: dict[str, Path] = {}
    files = sorted(
        (p for p in folder.iterdir() if p.suffix.lower() == ".xlsx" and not p.name.startswith("~$")),
        key=lambda p: p.stat().st_mtime,
    )
    for key, pattern in EXPORT_PATTERNS.items():
        for p in files:
            if re.search(pattern, p.name, flags=re.IGNORECASE):
                found[key] = p  # later (newer) files overwrite earlier ones
    return found


def default_breeding_start(today: date | None = None) -> date:
    """Next spring breeding season start, taken as 20 April."""
    today = today or date.today()
    year = today.year if today.month < 4 else today.year + 1
    return date(year, 4, 20)


@dataclass
class Herd:
    females: pd.DataFrame
    dairy_bulls: pd.DataFrame
    beef_bulls: pd.DataFrame
    animals: pd.DataFrame = field(default_factory=pd.DataFrame)
    scc_tests: pd.DataFrame = field(default_factory=pd.DataFrame)
    parentage: pd.DataFrame = field(default_factory=pd.DataFrame)
    kpis: pd.DataFrame = field(default_factory=pd.DataFrame)
    breeding_start: date | None = None
    sources: dict[str, Path] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)

    def summary(self) -> str:
        f = self.females
        lines = [
            f"Breeding season start: {self.breeding_start}",
            f"Females to breed: {len(f)}",
        ]
        if "mating_group" in f:
            for g, n in f["mating_group"].value_counts().items():
                lines.append(f"  {g}: {n}")
        if "marked_for_cull" in f:
            lines.append(f"  marked for culling: {int(f['marked_for_cull'].fillna(False).sum())}")
        if "recessive_carrier_of" in f:
            lines.append(f"  recessive carriers: {int(f['recessive_carrier_of'].fillna('').ne('').sum())}")
        lines.append(f"Dairy bulls: {len(self.dairy_bulls)}  Beef bulls: {len(self.beef_bulls)}")
        if self.issues:
            lines.append("Data issues:")
            lines += [f"  - {i}" for i in self.issues]
        return "\n".join(lines)


def _mating_group(row, breeding_start: pd.Timestamp) -> str:
    """``maiden_heifer`` if she'll be bred for the first time this season.

    Lactation 0 females older than ~20 months at the start of breeding are
    in-calf heifers that will have calved before the season, so they're bred
    as first-lactation cows.
    """
    lact = row.get("lactation")
    if pd.notna(lact) and lact >= 1:
        return "cow"
    dob = row.get("dob")
    if pd.isna(dob):
        return "unknown"
    months = (breeding_start - dob).days / 30.44
    return "maiden_heifer" if months < 20 else "first_calver"


def load_herd(folder: str | Path, breeding_start: date | None = None) -> Herd:
    """Load every export in ``folder`` and join them into a :class:`Herd`."""
    src = find_exports(folder)
    missing = [k for k in REQUIRED if k not in src]
    if missing:
        raise FileNotFoundError(f"Missing required exports in {folder}: {', '.join(missing)}")
    breeding_start = breeding_start or default_breeding_start()
    issues: list[str] = []

    ebi = L.load_ebi_profile(src["ebi"])
    ped = L.load_pedigree(src["pedigree"])

    # Base table: females with an EBI, i.e. the dairy females to be bred.
    females = ebi[ebi["sex"].eq("F")].copy()
    ped_cols = ["animal_id", "name", "breed", "purpose", "mgs", "herdbook_grade",
                "ho_pct", "fr_pct", "je_pct"]
    females = females.merge(ped[ped_cols], on="animal_id", how="left", validate="one_to_one")
    n = females["breed"].isna().sum()
    if n:
        issues.append(f"{n} females in the EBI Profile are missing from the Pedigree Herd Profile")

    # Sire disagreement between the two exports is worth knowing about.
    sire_ped = females["animal_id"].map(ped.set_index("animal_id")["sire"])
    clash = females["sire"].notna() & sire_ped.notna() & (females["sire"] != sire_ped)
    if clash.any():
        issues.append(f"{int(clash.sum())} females have a different sire in EBI vs Pedigree export")

    # Dam's details, where the dam is in the herd.
    dam = ped.set_index("animal_id")
    females["dam_jumbo"] = females["dam_id"].map(dam["jumbo"]).astype("string")
    females["dam_sire"] = females["dam_id"].map(dam["sire"]).astype("string")
    if "mgs" in females:
        # The Pedigree export's MGS is normally the dam's sire; fill gaps from the dam.
        females["mgs"] = females["mgs"].fillna(females["dam_sire"])
    females = females.drop(columns=["dam_sire"])
    dam_ebi = ebi.set_index("animal_id")["ebi"]
    females["dam_ebi"] = females["dam_id"].map(dam_ebi)

    # Genomic panels.
    panels = {k.split("_", 1)[1]: v for k, v in src.items() if k.startswith("genomic_")}
    if panels:
        geno = L.load_genomic_panels(panels)
        females = females.merge(geno, on="animal_id", how="left", validate="one_to_one")
        n = females["recessive_carrier_of"].isna().sum()
        if n:
            issues.append(f"{n} females have no genomic herd profile result")
    else:
        issues.append("No Genomic Herd Profile exports found: carrier screening unavailable")

    # C.O.W. profile (cows only).
    if "cow" in src:
        cow = L.load_cow_profile(src["cow"])
        keep = ["animal_id", "cow_rank", "cow_value", "cow_current_lact_profit",
                "cow_future_lacts_profit", "cow_net_replace_cost", "ms_305d_kg",
                "last_calving", "preg_diag", "expected_calving", "marked_for_cull"]
        females = females.merge(cow[keep], on="animal_id", how="left", validate="one_to_one")
        unmatched = set(cow["animal_id"]) - set(females["animal_id"])
        if unmatched:
            issues.append(f"{len(unmatched)} C.O.W. cows are not in the EBI Profile")

    # Milk recording joins on jumbo.
    def join_on_jumbo(df: pd.DataFrame, cols: list[str], label: str) -> None:
        nonlocal females
        df = df.drop_duplicates("jumbo")
        unmatched = set(df["jumbo"]) - set(females["jumbo"].dropna())
        if unmatched:
            issues.append(f"{len(unmatched)} {label} rows don't match a female by jumbo: "
                          + ", ".join(sorted(unmatched)[:10]))
        females = females.merge(df[["jumbo"] + cols], on="jumbo", how="left", validate="many_to_one")

    if "current_milk" in src:
        cm = L.load_current_milk_recording(src["current_milk"])
        join_on_jumbo(cm, ["calving_date", "days_in_milk", "dry_date", "milk_kg_305d",
                           "fat_pct_305d", "prot_pct_305d", "fp_kg_305d", "scc_000",
                           "milk_value"], "Current Milk Recording")
    if "lifetime_milk" in src:
        lm = L.load_lifetime_milk_recording(src["lifetime_milk"])
        join_on_jumbo(lm, ["status", "total_days_in_milk", "life_milk_kg", "life_fp_kg",
                           "tests_scc_over_250", "margin_per_day", "lifetime_rank"],
                      "Lifetime Milk Recording")
    scc_tests = pd.DataFrame()
    if "scc" in src:
        scc, scc_tests = L.load_scc(src["scc"])
        join_on_jumbo(scc, ["scc_avg_previous_lact", "scc_avg_current_lact", "dry_off_treatment"],
                      "Milk Recording SCC")
        hi = scc_tests[scc_tests["scc_000"] > 200].groupby("jumbo").size()
        females["scc_tests_over_200"] = females["jumbo"].map(hi).fillna(0).astype(int)

    bs = pd.Timestamp(breeding_start)
    females["age_months_at_breeding"] = ((bs - females["dob"]).dt.days / 30.44).round(1)
    females["mating_group"] = females.apply(_mating_group, axis=1, breeding_start=bs)
    if "marked_for_cull" in females:
        females["marked_for_cull"] = females["marked_for_cull"].astype("boolean").fillna(False)

    parentage = L.load_parentage(src["parentage"]) if "parentage" in src else pd.DataFrame()
    if not parentage.empty:
        bad = parentage[parentage[["dam_dna", "sire_dna"]].isin(["Mismatch", "Discovered"]).any(axis=1)]
        bad = bad[bad["animal_id"].isin(females["animal_id"])]
        if len(bad):
            issues.append(f"{len(bad)} females have a DNA parentage mismatch")

    dairy = L.load_dairy_bulls(src["dairy_bulls"])
    beef = L.load_beef_bulls(src["beef_bulls"]) if "beef_bulls" in src else pd.DataFrame()
    if beef.empty:
        issues.append("No Beef Active Bull List found")

    kpis = [L.load_kpis(src[k], k) for k in ("kpi", "coop") if k in src]

    females = females.sort_values(["mating_group", "ebi"], ascending=[True, False])
    return Herd(
        females=females.reset_index(drop=True),
        dairy_bulls=dairy,
        beef_bulls=beef,
        animals=ped,
        scc_tests=scc_tests,
        parentage=parentage,
        kpis=pd.concat(kpis, ignore_index=True) if kpis else pd.DataFrame(),
        breeding_start=breeding_start,
        sources=src,
        issues=issues,
    )
