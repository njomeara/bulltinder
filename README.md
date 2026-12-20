# Bull Tinder

Match every cow and heifer in the herd to an AI bull, using ICBF HerdPlus
exports (EBI, genomics, pedigree, milk recording) and the ICBF Active Bull
Lists, to maximise the profit of the next generation.

## Breeding planner app

**On Windows:** install Python from python.org (tick "Add python.exe to PATH"),
then double-click `start_bulltinder.bat`. It installs what it needs and opens
the planner in your browser, reading the exports in
`%USERPROFILE%\OneDrive\Claude\bulltinder` (edit the `.bat` if they move).

Or from a terminal:

```bash
pip install -e .
bulltinder app "C:\Users\me\OneDrive\Claude\bulltinder"
```

Set the target number of replacement heifers, AI start dates and weeks for
maiden heifers and cows, submission and conception rates, sexed or
conventional semen, and the bull-team rules in the sidebar. The planner:

1. Leaves out females under the minimum age (default 15 months at their AI
   start) and, optionally, cull-flagged and high-SCC cows.
2. Ranks the rest by EBI (optionally plus a weight on C.O.W.) and puts the
   best on dairy AI until the expected replacement heifers reach the target.
   The rest go to beef AI.
3. Estimates straws with repeats: in each 3-week cycle open females are
   served at the submission rate and hold at the conception rate. Expected
   heifers = in calf to AI x heifer calf % x calves that reach the herd.
4. Picks a team of dairy bulls (best EBI within calving-ease limits, at most
   N sons per sire, a minimum number of heifer-safe bulls) and gives each
   female the best team bull she isn't related to, with a cap per bull.
   Beef bulls are picked on DBI.

Relatedness is screened from pedigree only (sire and MGS) and bull carrier
status isn't in the bull list, so carrier females are flagged to check.

## Data loaders

```bash
pip install -e .
python -m bulltinder load "C:\Users\me\OneDrive\Claude\bulltinder" --out out
```

```python
from bulltinder import load_herd
herd = load_herd("path/to/exports")
herd.females      # one row per female to breed
herd.dairy_bulls  # ICBF Dairy Active Bull List
print(herd.summary())
```

Herd data never goes in this repo (`.gitignore` blocks `.xlsx`, `.csv`, `.pdf`).

## Exports it reads

Files are found by name; HerdPlus appends the export date and the newest file wins.

| Export | Key | Used for |
|---|---|---|
| EBI Profile (required) | `ebi` | Base list of females, EBI and sub-indexes, dam, sire |
| Pedigree Herd Profile (required) | `pedigree` | Breed %, MGS, all animals incl. males |
| ICBF Dairy Active Bull List (required) | `dairy_bulls` | Dairy bull proofs |
| ICBF Beef Active Bull List | `beef_bulls` | Beef bulls and DBI |
| C.O.W. Profile | `cow` | Cow's Own Worth, pregnancy, cull flag |
| Current / Lifetime Milk Recording | `current_milk`, `lifetime_milk` | Yields (to date and 305-day) |
| Milk Recording SCC | `scc` | SCC history (long table `scc_tests`) |
| Genomic Herd Profile (lethal, milk, myostatin, unwanted) | `genomic_*` | Recessive carriers, kappa casein, polled |
| Genomic Parentage Results | `parentage` | DNA-verified dam and sire |
| All KPI Data, co-op Milk Production | `kpi`, `coop` | Herd benchmarks |

## Data model

* `females`: one row per female with an EBI. `animal_id` is the tag as
  `IE` + 12 digits (HerdPlus writes the same tag as `372…` or `IE…`). `jumbo`
  is the herd number as text. `mating_group` is `cow`, `first_calver`
  (lactation 0 but over 20 months at breeding start, so she calves before the
  season) or `maiden_heifer`. `recessive_carrier_of` lists the recessive
  conditions she carries.
* `dairy_bulls`, `beef_bulls`: one row per bull, keyed by AI `code`.
* `animals`: the full pedigree export. `scc_tests`, `parentage`, `kpis`.

Genomic values are allele counts (0 free, 1 carrier, 2 homozygous); missing
means no result or not on that chip.

## Tests

```bash
pip install -e .[test]
pytest
```

The tests build small made-up exports with the same layout as the real ones.
