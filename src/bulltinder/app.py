"""Bull Tinder breeding planner (Streamlit).

Run with ``bulltinder app "C:\\path\\to\\exports"`` or
``streamlit run src/bulltinder/app.py -- --folder "C:\\path\\to\\exports"``.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

from bulltinder.model import default_breeding_start, load_herd
from bulltinder.plan import Settings, make_plan

st.set_page_config(page_title="Bull Tinder", page_icon="🐄", layout="wide")


def _cli_folder() -> str:
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", default=os.environ.get("BULLTINDER_DATA", ""))
    args, _ = parser.parse_known_args(sys.argv[1:])
    return args.folder


@st.cache_data(show_spinner="Reading HerdPlus exports...")
def _load(folder: str, mtimes: tuple):
    return load_herd(folder)


def _mtimes(folder: str) -> tuple:
    p = Path(folder)
    return tuple(sorted((f.name, f.stat().st_mtime) for f in p.glob("*.xlsx")))


def pct(label, value, help=None, key=None):
    return st.slider(label, 0, 100, int(round(value * 100)), help=help, key=key, format="%d%%") / 100


# ------------------------------------------------------------------ sidebar
d = Settings()
with st.sidebar:
    st.header("Herd data")
    folder = st.text_input("HerdPlus export folder", value=_cli_folder())

    st.header("Target and season")
    target = st.number_input("Replacement heifers wanted", 0, 500, d.target_heifers, step=1)
    cow_start = st.date_input("Cow AI start", default_breeding_start())
    heifer_start = st.date_input("Maiden heifer AI start", cow_start)
    c1, c2 = st.columns(2)
    heifer_weeks = c1.number_input("Heifer AI weeks", 0.0, 20.0, float(d.heifer_ai_weeks), 1.0)
    cow_weeks = c2.number_input("Cow AI weeks", 0.0, 20.0, float(d.cow_ai_weeks), 1.0)
    min_age = st.number_input("Minimum age to breed (months)", 10.0, 24.0, float(d.min_age_months), 0.5)

    st.header("Fertility (per 3-week cycle)")
    heifer_sub = pct("Heifer submission rate", d.heifer_submission)
    heifer_cr = pct("Heifer conception rate", d.heifer_conception)
    cow_sub = pct("Cow submission rate", d.cow_submission)
    cow_cr = pct("Cow conception rate", d.cow_conception)

    st.header("Semen and calves")
    heifer_sexed = st.checkbox("Sexed semen on maiden heifers", d.heifer_sexed)
    cow_sexed = st.checkbox("Sexed semen on cows", d.cow_sexed)
    sexed_factor = pct("Sexed conception vs conventional", d.sexed_conception_factor,
                       help="Sexed semen conception rate as a share of conventional.")
    fem_conv = pct("Heifer calves, conventional", d.female_pct_conventional)
    fem_sexed = pct("Heifer calves, sexed", d.female_pct_sexed)
    survival = pct("Heifer calves reaching the herd", d.heifer_survival,
                   help="Calf deaths and rearing losses from birth to first calving.")

    st.header("Which females")
    exclude_cull = st.checkbox("Leave out cows marked for culling", d.exclude_marked_for_cull)
    use_scc = st.checkbox("Leave out cows with high SCC", False)
    max_scc = st.number_input("SCC limit ('000, this lactation average)", 50, 2000, 250, 25,
                              disabled=not use_scc)
    cow_w = st.slider("Weight on C.O.W. (€) in ranking", 0.0, 0.5, d.cow_value_weight, 0.05,
                      help="Breeding score = EBI + weight × C.O.W. 0 ranks on EBI alone.")

    st.header("Bull team")
    team_size = st.slider("Bulls in team", 5, 15, d.team_size)
    min_heifer_bulls = st.slider("Heifer-safe bulls in team (at least)", 0, 10, d.min_heifer_bulls)
    max_share = pct("Most females per bull", d.max_share_per_bull)
    min_rel = st.slider("Minimum EBI reliability", 0, 99, int(d.min_ebi_rel), format="%d%%")
    max_hcd = st.number_input("Max heifer calving difficulty %", 0.0, 20.0, d.max_heifer_cd_pct, 0.5)
    max_ccd = st.number_input("Max cow calving difficulty %", 0.0, 10.0, d.max_cow_cd_pct, 0.1)
    max_sons = st.slider("Most sons of one sire", 1, 5, d.max_sons_per_sire)
    no_low = st.checkbox("Skip bulls with low semen availability", d.exclude_low_availability)
    st.caption("Extra € emphasis on bull sub-indexes")
    fert_w = st.slider("Fertility", 0.0, 1.0, 0.0, 0.1)
    milk_w = st.slider("Milk", 0.0, 1.0, 0.0, 0.1)
    health_w = st.slider("Health", 0.0, 1.0, 0.0, 0.1)

settings = Settings(
    target_heifers=int(target), cow_start=cow_start, heifer_start=heifer_start,
    cow_ai_weeks=cow_weeks, heifer_ai_weeks=heifer_weeks, min_age_months=min_age,
    cow_submission=cow_sub, heifer_submission=heifer_sub,
    cow_conception=cow_cr, heifer_conception=heifer_cr,
    cow_sexed=cow_sexed, heifer_sexed=heifer_sexed, sexed_conception_factor=sexed_factor,
    female_pct_conventional=fem_conv, female_pct_sexed=fem_sexed, heifer_survival=survival,
    exclude_marked_for_cull=exclude_cull, max_scc=float(max_scc) if use_scc else None,
    cow_value_weight=cow_w, team_size=team_size, min_heifer_bulls=min_heifer_bulls,
    min_ebi_rel=min_rel, exclude_low_availability=no_low, max_heifer_cd_pct=max_hcd,
    max_cow_cd_pct=max_ccd, max_sons_per_sire=max_sons, max_share_per_bull=max_share,
    fert_emphasis=fert_w, milk_emphasis=milk_w, health_emphasis=health_w,
)

# --------------------------------------------------------------------- main
st.title("🐄 Bull Tinder breeding planner")

if not folder or not Path(folder).is_dir():
    st.info("Enter the folder that holds your HerdPlus exports in the sidebar.")
    st.stop()
try:
    herd = _load(folder, _mtimes(folder))
except FileNotFoundError as e:
    st.error(str(e))
    st.stop()

plan = make_plan(herd, settings)
f = plan.females
dairy = f[f["decision"] == "dairy AI"]
beef = f[f["decision"] == "beef AI"]
excluded = f[f["decision"] == "not bred"]

m = st.columns(5)
m[0].metric("Heifers expected", f"{plan.expected_heifers:.1f}", f"target {plan.target_heifers}",
            delta_color="off")
m[1].metric("Females to dairy AI", len(dairy))
m[2].metric("Dairy straws", f"{dairy['exp_straws'].sum():.0f}")
m[3].metric("Beef straws", f"{beef['exp_straws'].sum():.0f}")
m[4].metric("Avg calf EBI (dairy)", f"€{dairy['exp_calf_ebi'].mean():.0f}" if len(dairy) else "–")

if plan.shortfall > 0.05:
    st.warning(f"Even with every eligible female on dairy AI you'd expect {plan.expected_heifers:.1f} "
               f"heifers, {plan.shortfall:.1f} short of the target. Try sexed semen, longer AI "
               "periods, or include younger heifers.")

young = excluded[excluded["exclude_reason"].str.startswith("under")]
if len(young):
    reach = (young["dob"] + pd.DateOffset(months=int(settings.min_age_months))).agg(["min", "max"])
    st.info(f"{len(young)} heifers are under {settings.min_age_months:g} months at their AI start and are "
            f"left out. They reach that age between {reach['min']:%d %b %Y} and {reach['max']:%d %b %Y}. "
            "Move the maiden heifer AI start in the sidebar to include them.")

st.subheader("Straws needed")
straws = plan.straws.rename(columns={
    "decision": "Plan", "group": "Group", "semen": "Semen", "females": "Females",
    "exp_straws": "Straws", "exp_in_calf": "In calf to AI", "exp_heifers": "Heifers"})
st.dataframe(straws.style.format({"Straws": "{:.0f}", "In calf to AI": "{:.1f}", "Heifers": "{:.1f}"}),
             hide_index=True, width="stretch")
st.caption("Straws include repeats: in each 3-week cycle, open females are served at the submission "
           "rate and hold at the conception rate. Beef AI runs for the same weeks as dairy AI.")

left, right = st.columns([3, 2])
with left:
    st.subheader("Dairy bull team")
    if plan.team.empty:
        st.warning("No bulls pass the filters. Loosen the calving difficulty or reliability limits.")
    else:
        cols = {"code": "Code", "name": "Name", "sire": "Sire", "ebi": "EBI", "ebi_rel": "Rel %",
                "milk_sub": "Milk €", "fert_sub": "Fert €", "heifer_cd_pct": "Heifer CD %",
                "cow_cd_pct": "Cow CD %", "heifer_safe": "Heifer safe", "supplier": "Supplier",
                "females": "Females", "exp_straws": "Straws"}
        st.dataframe(plan.team[list(cols)].rename(columns=cols).style.format(
            {"EBI": "{:.0f}", "Rel %": "{:.0f}", "Straws": "{:.0f}", "Females": "{:.0f}",
             "Heifer CD %": "{:.1f}", "Cow CD %": "{:.1f}"}, na_rep=""),
            hide_index=True, width="stretch")
with right:
    st.subheader("Beef bulls")
    if plan.beef_team.empty:
        st.write("No beef bull list loaded.")
    else:
        cols = {"code": "Code", "name": "Name", "breed": "Breed", "dbi": "DBI €",
                "cow_cd_pct": "Cow CD %", "heifer_cd_risk": "Heifer risk",
                "gestation_days": "Gestation", "supplier": "Supplier"}
        st.dataframe(plan.beef_team[list(cols)].rename(columns=cols).style.format(
            {"Cow CD %": "{:.1f}", "Gestation": "{:+.1f}"}, na_rep=""), hide_index=True,
                     width="stretch")

st.subheader("Mating list")
show = {"rank": "Rank", "jumbo": "Jumbo", "mating_group": "Group", "lactation": "Lact",
        "age_months": "Age (m)", "ebi": "EBI €", "cow_value": "C.O.W. €", "sire": "Sire",
        "mgs": "MGS", "decision": "Plan", "semen": "Semen", "bull": "Bull",
        "bull_name": "Bull name", "exp_calf_ebi": "Calf EBI €", "exp_straws": "Straws",
        "exp_heifers": "Heifers", "mating_note": "Notes", "exclude_reason": "Left out because"}
show = {k: v for k, v in show.items() if k in f}
choice = st.radio("Show", ["All", "Dairy AI", "Beef AI", "Not bred"], horizontal=True)
view = f if choice == "All" else f[f["decision"] == choice.replace("Not bred", "not bred")]
st.dataframe(view[list(show)].rename(columns=show).style.format(
    {"EBI €": "{:.0f}", "C.O.W. €": "{:.0f}", "Calf EBI €": "{:.0f}", "Straws": "{:.2f}",
     "Heifers": "{:.2f}", "Age (m)": "{:.1f}", "Lact": "{:.0f}"}, na_rep=""),
    hide_index=True, width="stretch", height=500)

st.download_button("Download mating list (CSV)", view[list(show)].rename(columns=show)
                   .to_csv(index=False).encode("utf-8"), "mating_list.csv", "text/csv")

with st.expander("Data notes"):
    st.write(f"Exports read from `{folder}`:")
    st.write(", ".join(sorted(p.name for p in herd.sources.values())))
    for issue in herd.issues or ["No data issues found."]:
        st.write("• " + issue)
    st.write("• Relatedness is screened from pedigree: a bull is skipped for a female if he is her "
             "sire or MGS, her half-brother (same sire) or half-uncle (his sire is her MGS). "
             "This isn't ICBF's full inbreeding calculation.")
    st.write("• Bull carrier status (HH1–HH5, CVM) isn't in the Active Bull List, so carrier cows "
             "are flagged in Notes for you to check.")
