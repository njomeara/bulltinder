"""Small synthetic HerdPlus exports that copy the real files' layout.

No real herd data lives in this repo: these fixtures are made up, but keep
the quirks of the real exports (title rows, group header rows, ``<br>`` in
headers, duplicate column names, footer notes, ``NO RESULT`` markers).
"""

from __future__ import annotations

from datetime import datetime

import pytest
from openpyxl import Workbook


def write_sheet(path, rows, title=None):
    wb = Workbook()
    ws = wb.active
    if title:
        ws.title = title
    for r in rows:
        ws.append(list(r))
    wb.save(path)
    return path


D = datetime

COW_A = 372213620441001  # 1001, lact 3
COW_B = 372213620451002  # 1002, lact 1, HH3 carrier
HFR_1 = 372213620462001  # 2001, heifer calf born 2026
HFR_2 = 372213620471501  # 1501, in-calf heifer born 2025


@pytest.fixture
def export_dir(tmp_path):
    write_sheet(tmp_path / "EBI_Profile_2026-12-20.xlsx", [
        ["EBI Profile"],
        ["Fb", "Animal Number", "Birth Date", "Sex", "Lact", "Dam", "Sire", "EBI €", "Geno",
         "Milk €", "Fert €", "Carb €", "Calv €", "Beef €", "Maint €", "Hlt €", "Mgt €",
         "Milk Kg", "Fat Kg", "Prot Kg", "Fat %", "Prot %", "Calv Int", "Surv %", "TB PTA"],
        [1001, COW_A, D(2021, 2, 1), "F", 3, "IE301096721078", "FJM", 180, "Y",
         40, 80, 10, 30, -5, 20, 10, 0, 100, 5.0, 4.0, 0.1, 0.05, -4.0, 1.5, 6.0],
        [1002, COW_B, D(2024, 2, 5), "F", 1, COW_A, "FR4103", 250, "Y",
         80, 100, 8, 40, -10, 12, 15, -2, -100, 12.0, 6.0, 0.3, 0.2, -6.0, 2.0, 7.0],
        [1501, HFR_2, D(2025, 2, 10), "F", 0, COW_A, "FR8893", 220, "Y",
         60, 90, 9, 35, 0, 15, 12, -1, 0, 9.0, 5.0, 0.2, 0.1, -5.0, 1.8, 7.5],
        [2001, HFR_1, D(2026, 2, 21), "F", 0, COW_B, "FR8893", 260, "Y",
         70, 110, 8, 20, 2, 18, 10, -5, -70, 6.8, 4.7, 0.17, 0.13, -4.9, 1.1, 8.3],
    ])
    write_sheet(tmp_path / "Pedigree_Herd_Profile_2026-12-20.xlsx", [
        ["Pedigree Herd Profile"],
        ["Jumbo", "Animal Number", "DOB", "Sex", "Breed", "Purpose", "Lact", "Name", "Sire",
         "MGS", "Grade", "Class", "Genotype Received", "Major Genes"],
        [1001, COW_A, D(2021, 2, 1), "F", "HO (91%)  FR (9%)", "Dairy", 3, "A 1001", "FJM",
         "ABO", "CSH", None, "Yes", "View"],
        [1002, COW_B, D(2024, 2, 5), "F", "HO (84%)  FR (16%)", "Dairy", 1, None, "FR4103",
         None, None, None, "Yes", "View"],
        [1501, HFR_2, D(2025, 2, 10), "F", "HO (80%)  FR (20%)", "Dairy", None, None, "FR8893",
         "FJM", None, None, "Yes", "View"],
        [2001, HFR_1, D(2026, 2, 21), "F", "HO (70%)  JE (30%)", "Dairy", None, None, "FR8893",
         "FR4103", None, None, "Yes", "View"],
        ["AA381", 372219740850381, D(2024, 6, 1), "M", "AA (100%)", "Beef", None,
         "STOCK BULL", "AA4743", "RMK", "PED", None, "Yes", "View"],
    ])
    write_sheet(tmp_path / "C.O.W._(Cows_Own_Worth)_Profile_2026-12-20.xlsx", [
        ["C.O.W. (Cow's Own Worth) Profile"],
        ["C.O.W.<br>Rank", "Jumbo", "Animal Number", "Lact", "C.O.W.<br>(€)",
         "C.O.W. Current Lact<br> Profit (€)", "C.O.W. Future Lacts<br> Profit (€)",
         "C.O.W. Net Replace <br> Cost (€)", "EBI (€)", "Milk Solids 305D F+P kg",
         "SCC <br>(,000 c/ml)", "Last <br> Calving Date", "Preg <br> Diag",
         "Expected <br> Calving Date", "Marked <br> For Culling"],
        [1, 1002, COW_B, 1, 2000, 120, 900, 1000, 250, 470, 60, D(2026, 2, 16), "IN CALF",
         D(2027, 2, 10), "NO"],
        [2, 1001, COW_A, 3, 900, 50, 300, 800, 180, 520, 300, D(2026, 3, 1), "IN CALF",
         D(2027, 3, 1), "YES"],
    ])
    yields = ["Milk (Kgs)", "Fat (%)", "Prot (%)", "Fat (Kgs)", "Prot (Kgs)", "F+P (Kgs)"]
    write_sheet(tmp_path / "Current_Milk_Recording_2026-12-20.xlsx", [
        ["Current Milk Recording"],
        ["Jumbo", "Breed", "Lact", "Calving Date", "DIM", "Dry Date"] + yields[:]
        + ["SCC", "Milk Value (€)"] + yields,
        [1001, "HO (91%)  FR (9%)", 3, D(2026, 3, 1), 230, None, 6000, 4.2, 3.5, 252, 210,
         462, 300, 2000, 7000, 4.3, 3.6, 301, 252, 553],
        [1002, "HO (84%)  FR (16%)", 1, D(2026, 2, 16), 297, D(2026, 12, 10), 5388, 4.85,
         3.83, 261, 206, 467, 60, 2086, 5388, 4.85, 3.83, 261, 206, 467],
    ])
    write_sheet(tmp_path / "Milk_Recording_SCC_2026-12-20.xlsx", [
        ["Milk Recording SCC\n (Printed 20/12/26)"],
        ["Animal Details", None, None, None, None, None, None, None, "Milk Recording SCC Results"],
        ["Jumbo", "Lact", "Calving Date", "Dry Date", "Treatment", "Days In Milk",
         "Days To Calving", "No. Treats", "Avg Previous", "Avg Current", "19-NOV-26",
         "17-SEP-26", None],
        ["1001", 3, D(2026, 3, 1), None, "Dry Tube and Sealer", 230, 133, None, 28, 300, 450,
         150, None],
        ["1002", 1, D(2026, 2, 16), D(2026, 12, 10), "Sealer Only", 297, 100, None, None, 60,
         None, 55, None],
    ], title="Milk Recording SCC")
    write_sheet(tmp_path / "Genomic_Herd_Profile_2026-12-20_lethal.xlsx", [
        ["Genomic Herd Profile"],
        ["Animal Number", "Animal Name", "DOB", "Sex", "Chip Type", "Holstein Haplotype 1",
         "Holstein Haplotype 3", "Complex Vertebral Malformation"],
        [COW_A, None, D(2021, 2, 1), "F", "IDBV5", 0, "NO RESULT", None],
        [COW_B, None, D(2024, 2, 5), "F", "IDBV6", 0, 1, 0],
        [HFR_1, None, D(2026, 2, 21), "F", "IDBV6", 0, 0, 0],
        [HFR_2, None, D(2025, 2, 10), "F", "IDBV6", "N/A - LOW CALL RATE", 0, 0],
    ])
    write_sheet(tmp_path / "Genomic_Herd_Profile_2026-12-20_milk.xlsx", [
        ["Genomic Herd Profile"],
        ["Animal Number", "Animal Name", "DOB", "Sex", "Chip Type", "Kappa Casein A",
         "Kappa Casein B"],
        [COW_B, None, D(2024, 2, 5), "F", "IDBV6", 1, 1],
        [HFR_1, None, D(2026, 2, 21), "F", "IDBV6", 0, 2],
    ])
    write_sheet(tmp_path / "ICBF_Dairy_Active_Bull_List__2026-12-20.xlsx", [
        ["ICBF Dairy Active Bull List \n (Printed 20/12/26)"],
        ["Animal Details", None, None, None, None, None, None, None, "EBI Details"],
        ["Rank", "Code", "Bull Name", "Sire", "Breed", "Status", "HO %", "GI", "EBI", "Rel(%)",
         "Proof", "Milk", "Fert", "Carbon", "Calv", "Beef", "Maint", "Mgmt", "Health", "M Kg",
         "F Kg", "P Kg", "F%", "P%", "Cl", "SU%", "M.Time", "Risk of Dairy Heifer CDiff",
         "Dairy Heifer CD%", "Dairy Heifer CD% Rel (%)", "Dairy Cow CD%",
         "Dairy Cow CD% Rel (%)", "Dairy Calv Recs", "Gest (Days)", "PTA %", "PTA Rel %",
         "Avail", "Supplier", None],
        [1, "FR2537", "TOPBIKE", "FR8893", "HO", "SRM", 75, "Yes", 345, 65, "GS", 55, 200, 29,
         44, -22, 29, -6, 17, -109, 4.9, 4.71, 0.16, 0.15, -12.99, 1.88, 16.34, "Low", 5.5,
         76, 2.3, 94, 369, -5.3, 7.9, 74, "High", "NCBC", None],
        [2, "FR8601", "HAS IT ALL", "FR7965", "HO", None, 100, "No", -150, 75, "DP-INT", 66,
         -116, -44, "0", 8, -42, -19, -2, 757, 15.34, 16.85, -0.22, -0.14, 6.96, -1.0, 2.0,
         "High*", 9.0, 70, 3.0, 90, 100, 1.0, 5.0, 60, "Low", "WWS", None],
        ["Key to Table:Ho% = Holstein Genes ..."],
    ], title="ICBF Dairy Active Bull List ")
    write_sheet(tmp_path / "ICBF_Beef_Active_Bull_List_2026-12-20.xlsx", [
        ["ICBF Beef Active Bull List"],
        ["Rank", "AI Code", "Name", "Breed", "Gene Ireland", "Dairy Calv Rec", "DBI<br>(€)",
         "DBI Reliab<br>(%)", "Dairy Beef Euro Star", "Calv Sub-Index<br>(€)",
         "Beef Sub-Index<br>(€)", "Beef Sub-Index Euro Star", "Dairy Cow Calv Diff<br>(%)",
         "Dairy Cow Reliab<br>(%)", "Dairy Heifer Calv Diff<br>(%)",
         "Dairy Heifer Reliab<br>(%)", "Risk", "Gestation<br>(days)", "Doc<br>(1-5 scale)",
         "Age at Finish<br>(days)", "Carcass Weight<br>(kg)", "Carcass Conf<br>(1-15 scale)",
         "Feed Intake<br>(kg)", "AI Comp"],
        [1, "AA2603", "DOMINO", "AA", "Yes", 226, 225, 64, 5.0, 67, 147, 5.0, 2.8, 91, 6.9, 64,
         "Moderate", -4.8, 0.05, -22.8, 20.8, 0.9, 0.4, "NCBC"],
    ])
    return tmp_path
