"""Low-level helpers for reading ICBF HerdPlus Excel exports.

HerdPlus exports share a few quirks:

* a title row (sometimes merged) above the real header, and on some reports
  a second row of group headings ("Animal Details", "EBI Details", ...);
* HTML ``<br>`` tags and stray whitespace inside header cells;
* repeated column names (e.g. Current Milk Recording has two blocks of
  Milk/Fat/Prot columns);
* footer rows holding a "Key to Table" note;
* text markers such as ``NO RESULT`` inside numeric columns.

Everything here is format plumbing. Loaders in :mod:`bulltinder.loaders`
decide what each column means.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

# Markers HerdPlus puts in numeric cells when there is no value.
MISSING_MARKERS = {"", "NO RESULT", "N/A", "N/A - LOW CALL RATE", "-", "NAN", "NONE"}


def clean_header(value: object) -> str:
    """Turn a raw header cell into a readable single-line label."""
    if value is None:
        return ""
    text = str(value)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def snake(label: str) -> str:
    """``'Dairy Heifer CD% Rel (%)'`` -> ``'dairy_heifer_cd_pct_rel_pct'``."""
    text = label.replace("%", " pct ").replace("€", " eur ").replace("+", " plus ")
    text = re.sub(r"[^0-9a-zA-Z]+", "_", text).strip("_").lower()
    return re.sub(r"_+", "_", text)


def _find_header_row(rows: list[tuple], scan: int = 8) -> int:
    """Index of the header row: the early row with the most text cells."""
    best, best_count = 0, -1
    for i, row in enumerate(rows[:scan]):
        count = sum(1 for c in row if isinstance(c, str) and c.strip())
        if count > best_count:
            best, best_count = i, count
    return best


def read_herdplus_sheet(path: str | Path, sheet: int | str = 0) -> pd.DataFrame:
    """Read one HerdPlus sheet into a DataFrame with cleaned, unique headers.

    Empty columns and fully blank rows are dropped. Duplicate header labels get
    a ``__2``, ``__3`` suffix so nothing is silently overwritten.
    """
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb[sheet] if isinstance(sheet, str) else wb.worksheets[sheet]
        rows = [tuple(r) for r in ws.iter_rows(values_only=True)]
    finally:
        wb.close()
    if not rows:
        return pd.DataFrame()

    h = _find_header_row(rows)
    width = max(len(r) for r in rows)
    header = [clean_header(c) for c in rows[h]] + [""] * (width - len(rows[h]))

    seen: dict[str, int] = {}
    labels = []
    for label in header:
        if not label:
            labels.append("")
            continue
        seen[label] = seen.get(label, 0) + 1
        labels.append(label if seen[label] == 1 else f"{label}__{seen[label]}")

    body = [list(r) + [None] * (width - len(r)) for r in rows[h + 1 :]]
    df = pd.DataFrame(body, columns=range(width))
    keep = [i for i, label in enumerate(labels) if label]
    df = df[keep]
    df.columns = [labels[i] for i in keep]
    df = df.dropna(how="all").reset_index(drop=True)
    return df


def to_number(series: pd.Series) -> pd.Series:
    """Numeric conversion that treats HerdPlus text markers as missing."""
    def conv(v):
        if v is None:
            return None
        if isinstance(v, str):
            s = v.strip()
            if s.upper() in MISSING_MARKERS:
                return None
            return s.replace(",", "")
        return v

    return pd.to_numeric(series.map(conv), errors="coerce")


def to_date(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce", dayfirst=True)


def to_text(series: pd.Series) -> pd.Series:
    """String column with blanks as missing; integers keep no ``.0`` suffix."""
    def conv(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return None
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        s = re.sub(r"\s+", " ", str(v)).strip()
        return s or None

    return series.map(conv).astype("string")


def normalise_tag(value: object) -> str | None:
    """Canonical animal ID ``IE`` + 12 digits.

    HerdPlus writes the same Irish tag as ``372213620441219`` (ISO numeric
    country code 372) or ``IE213620441219``. Non-Irish or non-tag values (AI
    codes like ``FR4103``) come back unchanged.
    """
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    s = re.sub(r"\s+", "", str(value)).upper()
    if not s:
        return None
    m = re.fullmatch(r"(?:372|IE)(\d{12})", s)
    if m:
        return "IE" + m.group(1)
    return s


def split_id_and_breed(value: object) -> tuple[str | None, str | None]:
    """``'372213620471881      SIX'`` -> ``('IE213620471881', 'SIX')``."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None, None
    parts = str(value).split()
    if not parts:
        return None, None
    ident = normalise_tag(parts[0])
    breed = parts[1] if len(parts) > 1 else None
    return ident, breed
