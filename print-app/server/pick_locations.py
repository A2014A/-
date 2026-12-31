"""
pick_locations.py — מיקומי ליקוט של מוצרים, לתצוגה באפליקציה בלבד (לא מודפס על מדבקות).

מייצאים מפריוריטי את דוח המלאי במחסן (מטענים, עם העמודות "פריט", "מיקום", "איתור ליקוט")
ושומרים אותו בשם C:\\BarTenderWebhook\\pick_locations.csv. השרת קורא אותו מחדש בכל פעם
שהקובץ משתנה - בלי הפעלה מחדש ובלי עדכון אפליקציה.

מיקום ליקוט = מיקום של מטען שבו "איתור ליקוט" = 1.
קובץ חסר או שבור - האפליקציה ממשיכה לעבוד, פשוט בלי מיקומים (או עם הגרסה התקינה האחרונה).
"""

import csv
import io
import logging
import os
from datetime import datetime

PICK_LOCATIONS_PATH = r"C:\BarTenderWebhook\pick_locations.csv"

COL_SKU = "פריט"
COL_LOCATION = "מיקום"
COL_PICK = "איתור ליקוט"

_cache = {"mtime": None, "locations": {}, "updated": ""}


def _decode(raw: bytes) -> str:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    for enc in ("utf-8-sig", "cp1255"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", errors="replace")


def _cell(value: str) -> str:
    """פריוריטי כותב ערכים כ-="..." כדי ש-Excel לא ימחק אפסים מובילים."""
    v = (value or "").strip()
    if v.startswith('="') and v.endswith('"'):
        v = v[2:-1]
    return v.replace('""', '"').strip()


def parse_pick_locations(text: str) -> dict:
    rows = csv.reader(io.StringIO(text), delimiter="\t")
    header = [_cell(h) for h in next(rows)]
    try:
        i_sku, i_loc, i_pick = header.index(COL_SKU), header.index(COL_LOCATION), header.index(COL_PICK)
    except ValueError:
        raise ValueError(f"חסרות עמודות {COL_SKU} / {COL_LOCATION} / {COL_PICK} בקובץ המיקומים")
    locations = {}
    for row in rows:
        if len(row) <= max(i_sku, i_loc, i_pick):
            continue
        sku, loc = _cell(row[i_sku]), _cell(row[i_loc])
        if sku and loc and _cell(row[i_pick]) == "1":
            locations.setdefault(sku, [])
            if loc not in locations[sku]:
                locations[sku].append(loc)
    return locations


def load_pick_locations(path: str = None):
    """מחזיר ({מק"ט: [מיקומים]}, "dd/mm/yyyy HH:MM" של עדכון הקובץ). קורא מחדש רק אם הקובץ השתנה."""
    path = path or PICK_LOCATIONS_PATH
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return {}, ""
    if mtime != _cache["mtime"]:
        try:
            with open(path, "rb") as f:
                _cache["locations"] = parse_pick_locations(_decode(f.read()))
            _cache["updated"] = datetime.fromtimestamp(mtime).strftime("%d/%m/%Y %H:%M")
        except Exception as e:
            logging.error(f"קובץ מיקומי הליקוט לא נקרא, ממשיכים עם הגרסה הקודמת: {e}")
        _cache["mtime"] = mtime
    return _cache["locations"], _cache["updated"]


def pick_location_text(sku: str, path: str = None) -> str:
    locations, _ = load_pick_locations(path)
    return ", ".join(locations.get(str(sku).strip(), []))
