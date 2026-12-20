"""One loader per HerdPlus export.

Each loader takes the path of one export and returns a tidy DataFrame with
snake_case columns and proper types. Animal IDs are normalised to
``IE`` + 12 digits (see :func:`bulltinder.io.normalise_tag`) in
``animal_id``, and herd numbers (jumbo) are kept as text in ``jumbo``.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .io import (
    normalise_tag,
    read_herdplus_sheet,
    snake,
    split_id_and_breed,
    to_date,
    to_number,
    to_text,
)


def _rename(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    """Rename with ``mapping``; any column it doesn't name is snake_cased."""
    return df.rename(columns={c: mapping.get(c, snake(c)) for c in df.columns})


def _numeric(df: pd.DataFrame, cols) -> pd.DataFrame:
    for c in cols:
        if c in df:
            df[c] = to_number(df[c])
    return df


def _dates(df: pd.DataFrame, cols) -> pd.DataFrame:
    for c in cols:
        if c in df:
            df[c] = to_date(df[c])
    return df


def _ids(df: pd.DataFrame, cols) -> pd.DataFrame:
    for c in cols:
        if c in df:
            df[c] = df[c].map(normalise_tag).astype("string")
    return df


def _jumbo(df: pd.DataFrame, col: str = "jumbo") -> pd.DataFrame:
    if col in df:
        df[col] = to_text(df[col])
    return df


# ---------------------------------------------------------------- herd females

EBI_COLUMNS = {
    "Fb": "jumbo",
    "Animal Number": "animal_id",
    "Birth Date": "dob",
    "Sex": "sex",
    "Lact": "lactation",
    "Dam": "dam_id",
    "Sire": "sire",
    "EBI €": "ebi",
    "Geno": "genotyped",
    "Milk €": "milk_sub",
    "Fert €": "fert_sub",
    "Carb €": "carbon_sub",
    "Calv €": "calving_sub",
    "Beef €": "beef_sub",
    "Maint €": "maint_sub",
    "Hlt €": "health_sub",
    "Mgt €": "mgmt_sub",
    "Milk Kg": "milk_kg",
    "Fat Kg": "fat_kg",
    "Prot Kg": "prot_kg",
    "Fat %": "fat_pct",
    "Prot %": "prot_pct",
    "Calv Int": "calving_interval",
    "Surv %": "survival_pct",
    "TB PTA": "tb_pta",
}


def load_ebi_profile(path: str | Path) -> pd.DataFrame:
    """EBI Profile: one row per female with her EBI and sub-indexes."""
    df = _rename(read_herdplus_sheet(path), EBI_COLUMNS)
    df = _ids(df, ["animal_id", "dam_id"])
    df = _jumbo(df)
    df["sire"] = df["sire"].map(normalise_tag).astype("string")
    df = _dates(df, ["dob"])
    num = [v for v in EBI_COLUMNS.values() if v not in
           {"jumbo", "animal_id", "dob", "sex", "dam_id", "sire", "genotyped"}]
    df = _numeric(df, num)
    df["genotyped"] = df["genotyped"].astype("string").str.upper().eq("Y")
    return df.dropna(subset=["animal_id"]).reset_index(drop=True)


PEDIGREE_COLUMNS = {
    "Jumbo": "jumbo",
    "Animal Number": "animal_id",
    "DOB": "dob",
    "Sex": "sex",
    "Breed": "breed",
    "Purpose": "purpose",
    "Lact": "lactation",
    "Name": "name",
    "Sire": "sire",
    "MGS": "mgs",
    "Grade": "herdbook_grade",
    "Class": "classification",
    "Genotype Received": "genotype_received",
    "Major Genes": "major_genes",
}


def parse_breed(text: object) -> dict[str, float]:
    """``'HO (91%)  FR (9%)'`` -> ``{'HO': 91.0, 'FR': 9.0}``."""
    import re

    if text is None or (isinstance(text, float) and pd.isna(text)):
        return {}
    return {b: float(p) for b, p in re.findall(r"([A-Z]{2,3})\s*\((\d+(?:\.\d+)?)%\)", str(text))}


def load_pedigree(path: str | Path) -> pd.DataFrame:
    """Pedigree Herd Profile: every animal in the herd, both sexes."""
    df = _rename(read_herdplus_sheet(path), PEDIGREE_COLUMNS)
    df = df.drop(columns=["major_genes"], errors="ignore")  # always the link text "View"
    df = _ids(df, ["animal_id"])
    df = _jumbo(df)
    for c in ("sire", "mgs"):
        df[c] = df[c].map(normalise_tag).astype("string")
    df = _dates(df, ["dob"])
    df = _numeric(df, ["lactation"])
    df["genotype_received"] = df["genotype_received"].astype("string").str.upper().eq("YES")
    pct = df["breed"].map(parse_breed)
    df["ho_pct"] = pct.map(lambda d: d.get("HO", 0.0))
    df["fr_pct"] = pct.map(lambda d: d.get("FR", 0.0))
    df["je_pct"] = pct.map(lambda d: d.get("JE", 0.0))
    return df.dropna(subset=["animal_id"]).reset_index(drop=True)


COW_COLUMNS = {
    "C.O.W. Rank": "cow_rank",
    "Jumbo": "jumbo",
    "Animal Number": "animal_id",
    "Lact": "lactation",
    "C.O.W. (€)": "cow_value",
    "C.O.W. Current Lact Profit (€)": "cow_current_lact_profit",
    "C.O.W. Future Lacts Profit (€)": "cow_future_lacts_profit",
    "C.O.W. Net Replace Cost (€)": "cow_net_replace_cost",
    "EBI (€)": "ebi",
    "Milk Solids 305D F+P kg": "ms_305d_kg",
    "SCC (,000 c/ml)": "scc_000",
    "Last Calving Date": "last_calving",
    "Preg Diag": "preg_diag",
    "Expected Calving Date": "expected_calving",
    "Marked For Culling": "marked_for_cull",
}


def load_cow_profile(path: str | Path) -> pd.DataFrame:
    """C.O.W. (Cow's Own Worth) Profile: cows only, with the cull flag."""
    df = _rename(read_herdplus_sheet(path), COW_COLUMNS)
    df = _ids(df, ["animal_id"])
    df = _jumbo(df)
    df = _dates(df, ["last_calving", "expected_calving"])
    df = _numeric(df, ["cow_rank", "lactation", "cow_value", "cow_current_lact_profit",
                       "cow_future_lacts_profit", "cow_net_replace_cost", "ebi",
                       "ms_305d_kg", "scc_000"])
    df["preg_diag"] = to_text(df["preg_diag"])
    df["marked_for_cull"] = df["marked_for_cull"].astype("string").str.upper().eq("YES")
    return df.dropna(subset=["animal_id"]).reset_index(drop=True)


# ------------------------------------------------------------- milk recording

_YIELD = ["Milk (Kgs)", "Fat (%)", "Prot (%)", "Fat (Kgs)", "Prot (Kgs)", "F+P (Kgs)"]
_YIELD_KEYS = ["milk_kg", "fat_pct", "prot_pct", "fat_kg", "prot_kg", "fp_kg"]


def load_current_milk_recording(path: str | Path) -> pd.DataFrame:
    """Current Milk Recording: current lactation per cow.

    The export has two blocks of yield columns with the same names. The first
    is the lactation to date (``*_to_date``), the second the 305-day figure
    (``*_305d``): they agree for dried-off cows and the second is larger for
    cows still milking.
    """
    mapping = {
        "Jumbo": "jumbo", "Breed": "breed", "Lact": "lactation",
        "Calving Date": "calving_date", "DIM": "days_in_milk", "Dry Date": "dry_date",
        "SCC": "scc_000", "Milk Value (€)": "milk_value",
    }
    for raw, key in zip(_YIELD, _YIELD_KEYS):
        mapping[raw] = f"{key}_to_date"
        mapping[f"{raw}__2"] = f"{key}_305d"
    df = _rename(read_herdplus_sheet(path), mapping)
    df = _jumbo(df)
    df = _dates(df, ["calving_date", "dry_date"])
    df = _numeric(df, [c for c in df.columns if c not in
                       {"jumbo", "breed", "calving_date", "dry_date"}])
    return df.dropna(subset=["jumbo"]).reset_index(drop=True)


LIFETIME_COLUMNS = {
    "Jumbo": "jumbo", "Breed": "breed", "Sire": "sire", "Lact": "lactation",
    "Last Calved": "last_calved", "Status": "status", "EBI (€)": "ebi",
    "Prod SI (€)": "prod_sub", "Fert SI (€)": "fert_sub", "Total Days": "total_days_in_milk",
    "Avg. Days Dry": "avg_days_dry", "M (Kgs)": "life_milk_kg", "F (Kgs)": "life_fat_kg",
    "P (Kgs)": "life_prot_kg", "F+P": "life_fp_kg", "F (%)": "life_fat_pct",
    "P (%)": "life_prot_pct", "SCC > 250": "tests_scc_over_250",
    "Margin per Day (€)": "margin_per_day", "Herd Rank": "lifetime_rank",
}


def load_lifetime_milk_recording(path: str | Path) -> pd.DataFrame:
    """Lifetime Milk Recording: totals across all lactations per cow."""
    df = _rename(read_herdplus_sheet(path), LIFETIME_COLUMNS)
    df = _jumbo(df)
    df["sire"] = df["sire"].map(normalise_tag).astype("string")
    df["status"] = to_text(df["status"])
    df = _dates(df, ["last_calved"])
    df = _numeric(df, [c for c in df.columns if c not in
                       {"jumbo", "breed", "sire", "last_calved", "status"}])
    return df.dropna(subset=["jumbo"]).reset_index(drop=True)


def load_scc(path: str | Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Milk Recording SCC.

    Returns ``(summary, tests)``: one row per cow with averages and dry-off
    treatment, and a long table of every recorded test (``jumbo``,
    ``test_date``, ``scc_000``).
    """
    raw = read_herdplus_sheet(path)
    fixed = {
        "Jumbo": "jumbo", "Lact": "lactation", "Calving Date": "calving_date",
        "Dry Date": "dry_date", "Treatment": "dry_off_treatment",
        "Days In Milk": "days_in_milk", "Days To Calving": "days_to_calving",
        "No. Treats": "n_treatments", "Avg Previous": "scc_avg_previous_lact",
        "Avg Current": "scc_avg_current_lact",
    }
    test_cols = [c for c in raw.columns if c not in fixed]
    summary = raw[list(fixed)].rename(columns=fixed)
    summary = _jumbo(summary)
    summary = _dates(summary, ["calving_date", "dry_date"])
    summary["dry_off_treatment"] = to_text(summary["dry_off_treatment"])
    summary = _numeric(summary, ["lactation", "days_in_milk", "days_to_calving",
                                 "n_treatments", "scc_avg_previous_lact",
                                 "scc_avg_current_lact"])
    summary = summary.dropna(subset=["jumbo"]).reset_index(drop=True)

    tests = raw[["Jumbo"] + test_cols].melt(id_vars="Jumbo", var_name="test_date",
                                             value_name="scc_000")
    tests = tests.rename(columns={"Jumbo": "jumbo"})
    tests = _jumbo(tests)
    tests["test_date"] = pd.to_datetime(tests["test_date"], format="%d-%b-%y", errors="coerce")
    tests["scc_000"] = to_number(tests["scc_000"])
    tests = tests.dropna(subset=["jumbo", "test_date", "scc_000"])
    return summary, tests.sort_values(["jumbo", "test_date"]).reset_index(drop=True)


# ------------------------------------------------------------------- genomics

def _genomic_panel(path: str | Path, prefix: str = "") -> tuple[pd.DataFrame, list[str]]:
    df = read_herdplus_sheet(path)
    meta = {"Animal Number", "Animal Name", "DOB", "Sex", "Chip Type"}
    tests = [c for c in df.columns if c not in meta]
    out = pd.DataFrame({"animal_id": df["Animal Number"].map(normalise_tag).astype("string")})
    if "Chip Type" in df:
        out["chip_type"] = to_text(df["Chip Type"])
    names = []
    for c in tests:
        name = prefix + snake(c)
        out[name] = to_number(df[c]).astype("Int64")
        names.append(name)
    return out.dropna(subset=["animal_id"]), names


GENOMIC_PANELS = {
    "lethal": ["holstein_haplotype_1", "holstein_haplotype_3", "holstein_haplotype_4",
               "holstein_haplotype_5", "bulldog_dwarfism_1", "development_duplication",
               "complex_vertebral_malformation"],
    "unwanted": ["blird", "progressive_ataxia"],
}

# Recessive conditions where a carrier x carrier mating risks an affected calf.
RECESSIVES = GENOMIC_PANELS["lethal"] + GENOMIC_PANELS["unwanted"]


def load_genomic_panels(paths: dict[str, str | Path]) -> pd.DataFrame:
    """Merge the Genomic Herd Profile panels into one row per animal.

    ``paths`` maps panel name (``lethal``, ``milk``, ``myostatin``,
    ``unwanted``) to its file. Values are allele counts: 0 = free, 1 =
    carrier, 2 = homozygous; missing means no result or not on the chip.
    Adds ``recessive_carrier_of``: the recessive conditions the animal carries.
    """
    merged: pd.DataFrame | None = None
    for panel, path in sorted(paths.items()):
        df, _ = _genomic_panel(path)
        if merged is None:
            merged = df
        else:
            df = df.drop(columns=["chip_type"], errors="ignore")
            merged = merged.merge(df, on="animal_id", how="outer")
    if merged is None:
        return pd.DataFrame(columns=["animal_id"])
    present = [c for c in RECESSIVES if c in merged]
    merged["recessive_carrier_of"] = merged[present].apply(
        lambda r: ",".join(c for c in present if pd.notna(r[c]) and r[c] > 0), axis=1
    ).astype("string")
    return merged.reset_index(drop=True)


def load_parentage(path: str | Path) -> pd.DataFrame:
    """Genomic Parentage Results: registered vs DNA-verified parents."""
    df = read_herdplus_sheet(path)
    out = pd.DataFrame({
        "animal_id": df["Tag Number"].map(normalise_tag).astype("string"),
        "dob": to_date(df["Date of Birth"]),
        "test_date": to_date(df["Test Date"]),
        "sex_registered": to_text(df["Sex Registered"]),
        "sex_dna": to_text(df["Sex Predicted by DNA"]),
    })
    for who in ("Dam", "Sire"):
        ids = df[f"{who} Registered"].map(split_id_and_breed)
        out[f"{who.lower()}_id"] = ids.map(lambda t: t[0]).astype("string")
        out[f"{who.lower()}_breed"] = ids.map(lambda t: t[1]).astype("string")
        out[f"{who.lower()}_dna"] = to_text(df[f"{who} Predicted by DNA"])
    return out.dropna(subset=["animal_id"]).reset_index(drop=True)


# ------------------------------------------------------------------ bull lists

DAIRY_BULL_COLUMNS = {
    "Rank": "rank", "Code": "code", "Bull Name": "name", "Sire": "sire",
    "Breed": "breed", "Status": "herdbook_status", "HO %": "ho_pct",
    "GI": "gene_ireland", "EBI": "ebi", "Rel(%)": "ebi_rel", "Proof": "proof",
    "Milk": "milk_sub", "Fert": "fert_sub", "Carbon": "carbon_sub",
    "Calv": "calving_sub", "Beef": "beef_sub", "Maint": "maint_sub",
    "Mgmt": "mgmt_sub", "Health": "health_sub", "M Kg": "milk_kg",
    "F Kg": "fat_kg", "P Kg": "prot_kg", "F%": "fat_pct", "P%": "prot_pct",
    "Cl": "calving_interval", "SU%": "survival_pct", "M.Time": "milking_time_s",
    "Risk of Dairy Heifer CDiff": "heifer_cd_risk",
    "Dairy Heifer CD%": "heifer_cd_pct", "Dairy Heifer CD% Rel (%)": "heifer_cd_rel",
    "Dairy Cow CD%": "cow_cd_pct", "Dairy Cow CD% Rel (%)": "cow_cd_rel",
    "Dairy Calv Recs": "calving_records", "Gest (Days)": "gestation_days",
    "PTA %": "tb_pta", "PTA Rel %": "tb_pta_rel", "Avail": "semen_availability",
    "Supplier": "supplier",
}

_DAIRY_TEXT = {"code", "name", "sire", "breed", "herdbook_status", "gene_ireland",
               "proof", "heifer_cd_risk", "semen_availability", "supplier"}


def load_dairy_bulls(path: str | Path) -> pd.DataFrame:
    """ICBF Dairy Active Bull List."""
    df = _rename(read_herdplus_sheet(path), DAIRY_BULL_COLUMNS)
    df["rank"] = to_number(df["rank"])
    df = df.dropna(subset=["rank"])  # drops the "Key to Table" footer
    for c in _DAIRY_TEXT & set(df.columns):
        df[c] = to_text(df[c])
    df["sire"] = df["sire"].map(normalise_tag).astype("string")
    df = _numeric(df, [c for c in df.columns if c not in _DAIRY_TEXT])
    df["gene_ireland"] = df["gene_ireland"].str.upper().eq("YES")
    df["rank"] = df["rank"].astype("Int64")
    return df.reset_index(drop=True)


BEEF_BULL_COLUMNS = {
    "Rank": "rank", "AI Code": "code", "Name": "name", "Breed": "breed",
    "Gene Ireland": "gene_ireland", "Dairy Calv Rec": "dairy_calving_records",
    "DBI (€)": "dbi", "DBI Reliab (%)": "dbi_rel", "Dairy Beef Euro Star": "dbi_stars",
    "Calv Sub-Index (€)": "calving_sub", "Beef Sub-Index (€)": "beef_sub",
    "Beef Sub-Index Euro Star": "beef_sub_stars",
    "Dairy Cow Calv Diff (%)": "cow_cd_pct", "Dairy Cow Reliab (%)": "cow_cd_rel",
    "Dairy Heifer Calv Diff (%)": "heifer_cd_pct", "Dairy Heifer Reliab (%)": "heifer_cd_rel",
    "Risk": "heifer_cd_risk", "Gestation (days)": "gestation_days",
    "Doc (1-5 scale)": "docility", "Age at Finish (days)": "age_at_finish_days",
    "Carcass Weight (kg)": "carcass_weight_kg", "Carcass Conf (1-15 scale)": "carcass_conf",
    "Feed Intake (kg)": "feed_intake_kg", "AI Comp": "supplier",
}

_BEEF_TEXT = {"code", "name", "breed", "gene_ireland", "heifer_cd_risk", "supplier"}


def load_beef_bulls(path: str | Path) -> pd.DataFrame:
    """ICBF Beef Active Bull List (Dairy Beef Index).

    Gestation, carcass and feed figures are proofs relative to the base, not
    absolute values.
    """
    df = _rename(read_herdplus_sheet(path), BEEF_BULL_COLUMNS)
    df["rank"] = to_number(df["rank"])
    df = df.dropna(subset=["rank"])
    for c in _BEEF_TEXT & set(df.columns):
        df[c] = to_text(df[c])
    df = _numeric(df, [c for c in df.columns if c not in _BEEF_TEXT])
    df["gene_ireland"] = df["gene_ireland"].str.upper().eq("YES")
    df["rank"] = df["rank"].astype("Int64")
    return df.reset_index(drop=True)


# ------------------------------------------------------------------ herd KPIs

def load_kpis(path: str | Path, source: str) -> pd.DataFrame:
    """All KPI Data or the co-op Milk Production report, as long rows."""
    df = read_herdplus_sheet(path)
    df = df.rename(columns={
        "Org Description": "org", "Year": "year", "BTE": "herd_designator",
        "Description": "kpi", "Your Herd": "herd", "National Herd": "benchmark",
        "Coop Avg": "benchmark", "Top 10": "top_10pct", "Rank out of 100": "rank_pct",
        "Star Rating": "stars",
    })
    df = df.dropna(subset=["kpi"])
    df["kpi"] = to_text(df["kpi"])
    df["source"] = source
    for c in ("year", "herd", "benchmark", "top_10pct", "rank_pct", "stars"):
        if c in df:
            df[c] = to_number(df[c])
    cols = [c for c in ["source", "org", "year", "kpi", "herd", "benchmark",
                        "top_10pct", "rank_pct", "stars"] if c in df]
    return df[cols].reset_index(drop=True)
