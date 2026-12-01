"""Validate incoming holdings without discarding extension fields or old defaults."""
import datetime
import math
import re


def normalize_holdings(value):
    def fail():
        raise ValueError("持仓数据格式不对")

    def day(v):
        if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            return False
        try:
            return datetime.date.fromisoformat(v).isoformat() == v
        except ValueError:
            return False

    def amount(v, zero=False):
        if isinstance(v, bool) or not isinstance(v, (str, int, float)) or isinstance(v, str) and not v.strip():
            return False
        try:
            n = float(v)
            return math.isfinite(n) and (n >= 0 if zero else n > 0)
        except (ValueError, OverflowError):
            return False

    if not isinstance(value, dict) or not isinstance(value.get("lots"), list):
        fail()
    out = {"settings": {}, "sells": [], "divs": [], **value}
    if not isinstance(out["settings"], dict):
        fail()
    for key in ("lots", "sells", "divs"):
        rows = out[key]
        if not isinstance(rows, list):
            fail()
        ids = set()
        normalized = []
        for row in rows:
            if (not isinstance(row, dict) or not isinstance(row.get("id"), str)
                    or not row["id"] or row["id"] in ids
                    or not isinstance(row.get("code"), str)
                    or not re.fullmatch(r"\d{5,6}", row["code"]) or not day(row.get("date"))):
                fail()
            ids.add(row["id"])
            fields = ("amount",) if key == "divs" else ("price", "shares")
            if key == "divs" and not day(row.get("ex")):
                fail()
            if any(not amount(row.get(k), key == "divs") for k in fields):
                fail()
            normalized.append({**row, **{k: float(row[k]) for k in fields}})
        out[key] = normalized
    settings = out["settings"] = dict(out["settings"])
    for key in ("favorites", "removed", "learned"):
        if key in settings and not isinstance(settings[key], list):
            fail()
    for key in ("premiums", "overrides", "targets"):
        if key in settings and (not isinstance(settings[key], dict)
                                or any(not amount(v, True) for v in settings[key].values())):
            fail()
        if key in settings:
            settings[key] = {k: float(v) for k, v in settings[key].items()}
    for key in ("rf", "portfolioPrincipal"):
        if settings.get(key) is not None:
            if not amount(settings[key], True):
                fail()
            settings[key] = float(settings[key])
    if (any(not isinstance(v, str) for k in ("favorites", "learned") for v in settings.get(k, []))
            or any(not isinstance(v, dict) or not isinstance(v.get("code"), str) for v in settings.get("removed", []))):
        fail()
    return out
