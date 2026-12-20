"""Breeding plan: which females go to dairy AI, how many straws, which bulls.

The plan has three steps:

1. **Expected outcome per female.** Each AI period is split into 21-day
   cycles. In every cycle an open female is served with the submission rate
   and holds with the conception rate, so repeats are counted. That gives
   expected straws, the chance she is in calf to AI, and expected heifer
   calves (female calf % x calf survival to joining the herd).
2. **Selection.** Eligible females (old enough, not culled) are ranked by
   breeding score (EBI, optionally blended with C.O.W.) and added to the dairy
   AI group until the expected replacement heifers reach the target. The rest
   go to beef AI.
3. **Bull team.** The best bulls from the ICBF Dairy Active Bull List, with
   calving-ease limits, sire-line diversity and enough heifer-safe bulls. Each
   dairy female is then given the best team bull she isn't related to (by her
   sire and maternal grandsire), with a cap on how many females one bull gets.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from .model import Herd, default_breeding_start

CYCLE_DAYS = 21


@dataclass
class Settings:
    # Target and season
    target_heifers: int = 25
    cow_start: date = field(default_factory=default_breeding_start)
    heifer_start: date | None = None  # None: same as cows
    cow_ai_weeks: float = 9
    heifer_ai_weeks: float = 3
    min_age_months: float = 15

    # Fertility (per 21-day cycle)
    cow_submission: float = 0.90
    heifer_submission: float = 0.95
    cow_conception: float = 0.50
    heifer_conception: float = 0.65

    # Semen
    cow_sexed: bool = False
    heifer_sexed: bool = False
    sexed_conception_factor: float = 0.85  # sexed CR as a share of conventional CR
    female_pct_conventional: float = 0.49
    female_pct_sexed: float = 0.90
    heifer_survival: float = 0.90  # heifer calf born -> joins the milking herd

    # Which females
    exclude_marked_for_cull: bool = True
    max_scc: float | None = None  # avg SCC ('000) this lactation; None = no limit
    cow_value_weight: float = 0.0  # breeding score = EBI + weight x C.O.W. (EUR)

    # Bull team
    team_size: int = 10
    min_heifer_bulls: int = 3
    min_ebi_rel: float = 0
    exclude_low_availability: bool = True
    max_heifer_cd_pct: float = 6.0
    max_cow_cd_pct: float = 3.0
    max_sons_per_sire: int = 2
    max_share_per_bull: float = 0.15  # most females any one bull gets
    fert_emphasis: float = 0.0  # extra EUR weight on the bull's sub-index
    milk_emphasis: float = 0.0
    health_emphasis: float = 0.0
    beef_team_size: int = 3

    @property
    def heifer_start_date(self) -> date:
        return self.heifer_start or self.cow_start


# --------------------------------------------------------------- arithmetic

def ai_outcome(weeks: float, submission: float, conception: float) -> tuple[float, float]:
    """Expected straws and chance of being in calf to AI for one female.

    A 3-week period is one cycle; a part cycle is served at a reduced
    submission rate in proportion to its length.
    """
    cycles = max(weeks, 0) * 7 / CYCLE_DAYS
    full = int(math.floor(cycles + 1e-9))
    parts = [1.0] * full + ([cycles - full] if cycles - full > 1e-9 else [])
    p_open, straws = 1.0, 0.0
    for part in parts:
        served = p_open * submission * part
        straws += served
        p_open -= served * conception
    return straws, 1.0 - p_open


def group_rates(s: Settings, group: str, dairy: bool = True) -> dict:
    heifer = group == "maiden_heifer"
    sexed = dairy and (s.heifer_sexed if heifer else s.cow_sexed)
    cr = s.heifer_conception if heifer else s.cow_conception
    if sexed:
        cr *= s.sexed_conception_factor
    return {
        "weeks": s.heifer_ai_weeks if heifer else s.cow_ai_weeks,
        "submission": s.heifer_submission if heifer else s.cow_submission,
        "conception": cr,
        "female_pct": s.female_pct_sexed if sexed else s.female_pct_conventional,
        "semen": "sexed" if sexed else "conventional",
    }


# ---------------------------------------------------------------- selection

def eligible_females(herd: Herd, s: Settings) -> pd.DataFrame:
    """All females with a breeding decision and the reason for it."""
    f = herd.females.copy()
    f["group"] = f["mating_group"].replace({"first_calver": "cow"})
    start = f["group"].map({"maiden_heifer": pd.Timestamp(s.heifer_start_date)}).fillna(
        pd.Timestamp(s.cow_start))
    f["age_months"] = ((start - f["dob"]).dt.days / 30.44).round(1)

    reason = pd.Series("", index=f.index, dtype="object")
    reason[f["age_months"] < s.min_age_months] = f"under {s.min_age_months:g} months"
    if s.exclude_marked_for_cull and "marked_for_cull" in f:
        reason[(reason == "") & f["marked_for_cull"].fillna(False).astype(bool)] = "marked for culling"
    if s.max_scc is not None and "scc_avg_current_lact" in f:
        reason[(reason == "") & (f["scc_avg_current_lact"] > s.max_scc)] = f"SCC over {s.max_scc:g}"
    f["exclude_reason"] = reason

    cow_value = f["cow_value"] if "cow_value" in f else 0
    f["breeding_score"] = f["ebi"] + s.cow_value_weight * pd.Series(cow_value, index=f.index).fillna(0)
    return f


def _expected(f: pd.DataFrame, s: Settings, dairy: bool) -> pd.DataFrame:
    rows = []
    for g in f["group"]:
        r = group_rates(s, g, dairy)
        straws, preg = ai_outcome(r["weeks"], r["submission"], r["conception"])
        rows.append({
            "semen": r["semen"] if dairy else "beef",
            "exp_straws": straws,
            "p_in_calf_ai": preg,
            "exp_heifers": preg * r["female_pct"] * s.heifer_survival if dairy else 0.0,
        })
    return pd.DataFrame(rows, index=f.index)


# --------------------------------------------------------------- bull team

def score_bulls(bulls: pd.DataFrame, s: Settings) -> pd.Series:
    return (bulls["ebi"]
            + s.fert_emphasis * bulls["fert_sub"].fillna(0)
            + s.milk_emphasis * bulls["milk_sub"].fillna(0)
            + s.health_emphasis * bulls["health_sub"].fillna(0))


def _bull_pool(herd: Herd, s: Settings) -> pd.DataFrame:
    b = herd.dairy_bulls.copy()
    b = b[b["ebi"].notna() & (b["ebi_rel"].fillna(0) >= s.min_ebi_rel)]
    if s.exclude_low_availability:
        b = b[b["semen_availability"].fillna("").str.upper().ne("LOW")]
    b["score"] = score_bulls(b, s)
    b["heifer_safe"] = (b["heifer_cd_pct"] <= s.max_heifer_cd_pct) & \
        b["heifer_cd_risk"].fillna("").str.upper().eq("LOW")
    b["cow_safe"] = b["cow_cd_pct"] <= s.max_cow_cd_pct
    b = b[b["cow_safe"] | b["heifer_safe"]]
    return b.sort_values("score", ascending=False)


def select_team(herd: Herd, s: Settings, need_heifer_bulls: bool = True) -> pd.DataFrame:
    """Pick ``team_size`` bulls: best score, sire-line limit, heifer-safe quota."""
    pool = _bull_pool(herd, s)
    team, per_sire = [], {}

    def take(row) -> bool:
        sire = row["sire"] if pd.notna(row["sire"]) else row["code"]
        if per_sire.get(sire, 0) >= s.max_sons_per_sire or row["code"] in {t["code"] for t in team}:
            return False
        per_sire[sire] = per_sire.get(sire, 0) + 1
        team.append(row)
        return True

    if need_heifer_bulls:
        n = 0
        for _, row in pool[pool["heifer_safe"]].iterrows():
            if n >= min(s.min_heifer_bulls, s.team_size):
                break
            n += take(row)
    for _, row in pool[pool["cow_safe"]].iterrows():
        if len(team) >= s.team_size:
            break
        take(row)
    if not team:
        return pool.head(0)
    return pd.DataFrame(team).sort_values("score", ascending=False).reset_index(drop=True)


def _related(female, bull) -> str:
    """Why this bull is too close to her, or '' if fine (pedigree-based screen)."""
    fam = {x for x in (female.get("sire"), female.get("mgs")) if isinstance(x, str) and x}
    if bull["code"] in fam:
        return "bull is her sire or grandsire"
    if isinstance(bull.get("sire"), str) and bull["sire"] == female.get("sire"):
        return "bull is her half-brother"
    if isinstance(bull.get("sire"), str) and bull["sire"] == female.get("mgs"):
        return "bull is her half-uncle"
    return ""


def assign_bulls(dairy: pd.DataFrame, team: pd.DataFrame, s: Settings) -> pd.DataFrame:
    """Give each dairy-AI female the best team bull that is safe for her."""
    out = dairy.copy()
    out["bull"] = pd.NA
    out["bull_name"] = pd.NA
    out["bull_ebi"] = float("nan")
    out["mating_note"] = ""
    if team.empty or out.empty:
        out["mating_note"] = "no bulls in team"
        return out
    cap = max(1, math.ceil(s.max_share_per_bull * len(out)))
    used = {c: 0 for c in team["code"]}

    for idx in out.sort_values("breeding_score", ascending=False).index:
        f = out.loc[idx]
        heifer = f["group"] == "maiden_heifer"
        options, notes = [], []
        for _, b in team.iterrows():
            if heifer and not b["heifer_safe"]:
                continue
            if not heifer and not b["cow_safe"]:
                continue
            why = _related(f, b)
            if why:
                notes.append(f"{b['code']}: {why}")
                continue
            options.append(b)
        if not options:
            out.at[idx, "mating_note"] = "no safe bull in team; " + "; ".join(notes)
            continue
        under_cap = [b for b in options if used[b["code"]] < cap]
        pick = (under_cap or options)[0]  # team is sorted best first
        used[pick["code"]] += 1
        out.at[idx, "bull"] = pick["code"]
        out.at[idx, "bull_name"] = pick["name"]
        out.at[idx, "bull_ebi"] = pick["ebi"]
        if not under_cap:
            out.at[idx, "mating_note"] = "bull cap exceeded"
    out["exp_calf_ebi"] = (out["ebi"] + out["bull_ebi"]) / 2
    if "recessive_carrier_of" in out:
        carrier = out["recessive_carrier_of"].fillna("")
        note = "carrier of " + carrier.str.replace("_", " ") + ": check the bull is free"
        out["mating_note"] = out["mating_note"].where(carrier == "", (out["mating_note"] + "; " + note).str.lstrip("; "))
    return out


def select_beef_team(herd: Herd, s: Settings) -> pd.DataFrame:
    b = herd.beef_bulls
    if b is None or b.empty:
        return pd.DataFrame()
    b = b[b["cow_cd_pct"] <= s.max_cow_cd_pct + 1.0].sort_values("dbi", ascending=False)
    if s.exclude_low_availability and "semen_availability" in b:
        b = b[b["semen_availability"].fillna("").str.upper().ne("LOW")]
    heifer = b[b["heifer_cd_risk"].fillna("").str.upper().eq("LOW")].head(1)
    team = pd.concat([b.head(s.beef_team_size), heifer]).drop_duplicates("code")
    return team.reset_index(drop=True)


# ------------------------------------------------------------------- the plan

@dataclass
class Plan:
    females: pd.DataFrame
    team: pd.DataFrame
    beef_team: pd.DataFrame
    straws: pd.DataFrame
    expected_heifers: float
    target_heifers: int

    @property
    def shortfall(self) -> float:
        return max(0.0, self.target_heifers - self.expected_heifers)


def make_plan(herd: Herd, s: Settings) -> Plan:
    f = eligible_females(herd, s)
    ok = f[f["exclude_reason"] == ""].sort_values("breeding_score", ascending=False)
    dairy_exp = _expected(ok, s, dairy=True)

    cum = dairy_exp.loc[ok.index, "exp_heifers"].cumsum()
    # Take females until the running total first reaches the target.
    n_take = int((cum < s.target_heifers - 1e-9).sum()) + 1
    n_take = min(n_take, len(ok)) if s.target_heifers > 0 else 0
    dairy_idx = ok.index[:n_take]
    beef_idx = ok.index[n_take:]

    f["decision"] = "not bred"
    f.loc[dairy_idx, "decision"] = "dairy AI"
    f.loc[beef_idx, "decision"] = "beef AI"
    f["rank"] = pd.NA
    f.loc[ok.index, "rank"] = range(1, len(ok) + 1)

    f[["semen", "exp_straws", "p_in_calf_ai", "exp_heifers"]] = pd.DataFrame(
        {"semen": pd.NA, "exp_straws": 0.0, "p_in_calf_ai": 0.0, "exp_heifers": 0.0}, index=f.index)
    f.loc[dairy_idx, ["semen", "exp_straws", "p_in_calf_ai", "exp_heifers"]] = dairy_exp.loc[dairy_idx]
    if len(beef_idx):
        beef_exp = _expected(ok.loc[beef_idx], s, dairy=False)
        f.loc[beef_idx, ["semen", "exp_straws", "p_in_calf_ai", "exp_heifers"]] = beef_exp

    dairy = f.loc[dairy_idx]
    need_heifer = bool((dairy["group"] == "maiden_heifer").any())
    team = select_team(herd, s, need_heifer_bulls=need_heifer)
    assigned = assign_bulls(dairy, team, s)
    for c in ("bull", "bull_name", "bull_ebi", "exp_calf_ebi", "mating_note"):
        f[c] = pd.NA if c in ("bull", "bull_name", "mating_note") else float("nan")
        f.loc[assigned.index, c] = assigned[c]

    beef_team = select_beef_team(herd, s)
    if not beef_team.empty and len(beef_idx):
        heifer_beef = beef_team[beef_team["heifer_cd_risk"].fillna("").str.upper().eq("LOW")]
        best_cow, best_heifer = beef_team.iloc[0], (heifer_beef.iloc[0] if len(heifer_beef) else None)
        for idx in beef_idx:
            b = best_heifer if (f.at[idx, "group"] == "maiden_heifer" and best_heifer is not None) else best_cow
            f.at[idx, "bull"], f.at[idx, "bull_name"] = b["code"], b["name"]

    if not team.empty:
        use = f[f["decision"] == "dairy AI"].groupby("bull").agg(
            females=("animal_id", "size"), exp_straws=("exp_straws", "sum"))
        team = team.merge(use, left_on="code", right_index=True, how="left")
        team[["females", "exp_straws"]] = team[["females", "exp_straws"]].fillna(0)

    bred = f[f["decision"] != "not bred"]
    straws = (bred.groupby(["decision", "group", "semen"], dropna=False)
              .agg(females=("animal_id", "size"), exp_straws=("exp_straws", "sum"),
                   exp_in_calf=("p_in_calf_ai", "sum"), exp_heifers=("exp_heifers", "sum"))
              .reset_index())

    f = f.sort_values(["decision", "rank"], key=lambda c: c.map(
        {"dairy AI": 0, "beef AI": 1, "not bred": 2}) if c.name == "decision" else c)
    return Plan(
        females=f.reset_index(drop=True),
        team=team,
        beef_team=beef_team,
        straws=straws,
        expected_heifers=float(f["exp_heifers"].sum()),
        target_heifers=s.target_heifers,
    )
