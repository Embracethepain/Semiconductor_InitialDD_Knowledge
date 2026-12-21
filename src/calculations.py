"""Cross-check a closed subset of workbook formulas in a fresh, memory-only model."""

import datetime
import math
import re
from collections import Counter

from openpyxl.formula.tokenizer import Tokenizer, TokenizerError
from openpyxl.utils.cell import coordinate_to_tuple, quote_sheetname, range_boundaries
from openpyxl.utils.datetime import WINDOWS_EPOCH, from_ISO8601, to_excel

# Pure functions only. No external, user-defined, volatile or indirect calls.
PURE = frozenset(
    [
        "ABS",
        "AND",
        "CHOOSE",
        "COLUMN",
        "COUNT",
        "COUNTA",
        "COUNTBLANK",
        "COUNTIF",
        "COUNTIFS",
        "DATE",
        "EXACT",
        "FALSE",
        "IF",
        "IFERROR",
        "INDEX",
        "INT",
        "ISBLANK",
        "ISNUMBER",
        "ISTEXT",
        "LEFT",
        "LEN",
        "LN",
        "LOG10",
        "MATCH",
        "MAX",
        "MID",
        "MIN",
        "MONTH",
        "NOT",
        "OR",
        "PRODUCT",
        "RIGHT",
        "ROUND",
        "ROUNDDOWN",
        "ROUNDUP",
        "ROWS",
        "SUM",
        "SUMPRODUCT",
        "TEXT",
        "TRIM",
        "TRUE",
        "VALUE",
        "YEAR",
    ]
)
ADDRESS = re.compile(
    r"(?:(?:'((?:[^']|'')+)'|([\w.]+))!)?(\$?[A-Za-z]{1,3}\$?[1-9]\d{0,6}(?::\$?[A-Za-z]{1,3}\$?[1-9]\d{0,6})?)"
)


def analyze(expression, sheet, names):
    if not expression or len(expression) > 8192:
        raise ValueError
    inputs = {}
    functions = set()
    area = 0
    depth = 0
    for tok in Tokenizer(expression).items:
        if tok.subtype == "OPEN":
            depth += 1
            if depth > 64:
                raise ValueError
            if tok.type == "FUNC":
                name = tok.value[:-1].upper()
                if name not in PURE:
                    raise ValueError
                functions.add(name)
        if tok.subtype == "CLOSE":
            depth -= 1
        if tok.subtype == "RANGE":
            match = ADDRESS.fullmatch(tok.value)
            if not match:
                raise ValueError
            quoted, plain, addr = match.groups()
            target = names[
                (quoted.replace("''", "'") if quoted else plain or sheet).casefold()
            ]
            left, top, right, bottom = range_boundaries(addr)
            if not (1 <= left <= right <= 16384 and 1 <= top <= bottom <= 1048576):
                raise ValueError
            area += (right - left + 1) * (bottom - top + 1)
            if area > 100000:
                raise ValueError
            inputs[(target, addr)] = None
        if tok.type in ("ARRAY", "LITERAL") or tok.subtype == "ERROR":
            raise ValueError
    if depth != 0:
        raise ValueError
    return list(inputs), functions


def constant(entry):
    kind = entry["type"]
    value = entry["value"]
    if kind == "d":
        return to_excel(from_ISO8601(value))
    if kind == "n":
        x = float(value)
        if math.isfinite(x):
            return x
    if kind == "b" and value in ("0", "1"):
        return value == "1"
    if kind in ("s", "str", "inlineStr"):
        return value
    raise ValueError


def compare(cell, result):
    if isinstance(result, (datetime.date, datetime.time, datetime.timedelta)):
        result = to_excel(result)
    if type(result) not in (str, int, float, bool) or (
        type(result) is float and not math.isfinite(result)
    ):
        return "engine_error"
    cached = cell["cached_unverified"]
    if cached in ("", None):
        return "no_cache"
    if cell["type"] == "n" and type(result) in (float, int):
        equal = math.isclose(float(cached), result, rel_tol=1e-10, abs_tol=1e-10)
    elif cell["type"] == "b" and type(result) is bool:
        equal = cached == str(int(result))
    else:
        equal = cell["type"] == "str" and type(result) is str and cached == result
    return "agrees" if equal else "differs"


def cross_check(sheets, rows, epoch):
    """No OOXML, cache values, source paths or connections reach the comparison engine."""
    import formualizer

    names = {s["name"].casefold(): s["name"] for s in sheets}
    cross = {name: Counter() for name in names.values()}
    formulas = []
    literals = []
    blocked = epoch != WINDOWS_EPOCH
    for sheet, cells in rows:
        for cell in cells:
            ref = (sheet, *coordinate_to_tuple(cell["cell"]))
            if "formula" not in cell:
                try:
                    literals.append((ref, constant(cell)))
                except (TypeError, ValueError):
                    blocked = True
                continue
            formulas.append((ref, cell))
            try:
                if cell["attributes"]:
                    raise ValueError
                deps, functions = analyze(cell["formula"], sheet, names)
                cell["precedents"] = [f"{quote_sheetname(s)}!{a}" for s, a in deps]
                cell["functions"] = sorted(functions)
                cross[sheet].update(sorted({s for s, _ in deps if s != sheet}))
            except (TokenizerError, ValueError, TypeError, KeyError, IndexError):
                cell["precedents"] = None
                blocked = True
    if formulas and not blocked:
        try:
            wb = formualizer.Workbook()
            for sheet in names.values():
                if sheet not in wb.sheet_names:
                    wb.add_sheet(sheet)
            for ref, v in literals:
                wb.set_value(*ref, v)
            for ref, cell in formulas:
                wb.set_formula(*ref, cell["formula"])
            wb.evaluate_all()
            for ref, cell in formulas:
                cell["cache_check"] = compare(cell, wb.get_value(*ref))
        except (ValueError, TypeError, OverflowError, RuntimeError, KeyError):
            blocked = True
    totals = Counter()
    checks = {s: Counter() for s in names.values()}
    exceptions = []
    for (sheet, *_), cell in formulas:
        if blocked:
            cell["cache_check"] = "not_checked"
        verdict = cell["cache_check"]
        totals[verdict] += 1
        checks[sheet][verdict] += 1
        if verdict != "agrees" and len(exceptions) < 50:
            exceptions.append([sheet, cell["cell"], verdict])
    for s in sheets:
        s["formulas_using_other_sheets"] = dict(cross[s["name"]])
        s["cache_checks"] = dict(checks[s["name"]])
    return {
        "engine": "Formualizer 0.18.0, independent comparison only",
        "tolerance": "1e-10 relative or absolute for numbers, exact text and booleans",
        "totals": dict(totals),
        "first_50_exceptions": exceptions,
    }
