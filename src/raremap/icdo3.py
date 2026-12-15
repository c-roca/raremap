"""Parse ICD-O-3 topography and morphology cells into criteria (Task 2, step 2b).

A source row has one topography cell and one morphology cell. The morphology
cell may be split by site ("C18, C19: 8020-8022, ... C20: 8140"): each site
segment becomes its own criterion. Codes before the first segment pair with
the topography cell.

Only these content fixes are made, and each one is logged as a ``Change``
(source_row, field, original, fixed, rule):

topography (also site lists inside the morphology cell)
    missing_comma   "C60.9 C63.2"   -> "C60.9, C63.2"
    and_to_comma    "C58 and C62"   -> "C58, C62"
    double_c        "CC51.0"        -> "C51.0"
    trailing_dot    "C75.0."        -> "C75.0"
    range_add_c     "C10.8-10.9"    -> "C10.8-C10.9" (left end has the C)
morphology
    semicolon       "8051-8076;"    -> "8051-8076,"
    missing_comma   "8001 8003"     -> "8001, 8003"
    short_range     "8071-72"       -> "8071-8072"
    trailing_dot    "8982."         -> "8982"
    and_to_comma    "8152 and 8157" -> "8152, 8157"
    borderline_text_dropped
                    "9421/1 bordeline tumour" -> "9421/1" (/1 already means borderline)
    borderline_note "8590-8592 borderline malignancy" -> "8590-8592", note "borderline"
                    (no behaviour code is added)
    borderline_excluded_from_analyses
                    "8620/1 this is included in the list ... border line" -> "8620/1",
                    note "borderline", and the row is flagged
    not_in_own_criterion
                    "8144 (not in C30.0, C31)" -> 8144 in its own criterion, same
                    sites, excluded_topography + [C30.0, C31]
criterion
    dedupe          a repeated item is removed

Exclusions are read only from clear patterns: "all cancer(s) sites except
<codes>" and "<codes> (NOT in <codes>)" / "(except <codes>)".

Anything else is never fixed: the item is flagged (e.g. "18.2-18.9",
"-8512", "9392/34", "8825.1 borderline", free text). "C7, C8" gets its
own reason ("likely C07, C08") but is not fixed. A criterion is only built when every part of
it reads cleanly; otherwise it is left out and the row is flagged, so a
partial reading never widens or narrows what the source says.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

TOPO = r"C\d{2}(?:\.\d)?"
TOPO_ITEM = re.compile(rf"^{TOPO}(?:-{TOPO})?$")
MORPH = r"\d{4}(?:/\d)?"
MORPH_ITEM = re.compile(rf"^{MORPH}(?:-{MORPH})?$")

# Lenient forms, used only to find separators between codes.
_TOPO_SHAPE = r"C{1,2}\d{2}(?:\.\d)?(?:-C?\d{2}(?:\.\d)?)?"
_LOOSE_TOPO = _TOPO_SHAPE + r"\.?"
_LOOSE_MORPH = r"\d{4}(?:/\d)?(?:-\d{2,4}(?:/\d)?)?"

TOPOGRAPHY = "icdo3_topography"
MORPHOLOGY = "icdo3_morphology"


@dataclass
class Change:
    """One content change, for the change log."""

    source_row: str
    field: str
    original: str
    fixed: str
    rule: str


@dataclass
class Icdo3Result:
    criteria: list[dict] = field(default_factory=list)
    changes: list[Change] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    morphology_note: str = ""


@dataclass
class _SiteSpec:
    topography: list[str] = field(default_factory=list)
    excluded: list[str] = field(default_factory=list)
    all_sites: bool = False
    readable: bool = True
    text: str = ""


class _Parser:
    def __init__(self, source_row: str):
        self.row = source_row
        self.result = Icdo3Result()

    # -- logging -----------------------------------------------------------

    def change(self, fld: str, original: str, fixed: str, rule: str) -> None:
        self.result.changes.append(Change(self.row, fld, original, fixed, rule))

    def flag(self, kind: str, text: str, why: str) -> None:
        """Flag an unreadable item; kind is "topography" or "morphology"."""
        short = text if len(text) <= 40 else text[:39] + "…"
        self.result.flags.append(f"{kind} '{short}': {why}")

    # -- separator rules (whole cell) --------------------------------------

    def _sub(self, pattern: str, text: str, fld: str, rule: str, sep: str = ", ") -> str:
        """Replace the separator between two codes; log "a<old>b" -> "a, b"."""

        def repl(m: re.Match) -> str:
            self.change(fld, m.group(0) + m.group("b"), m.group("a") + sep + m.group("b"), rule)
            return m.group("a") + sep

        return re.sub(pattern, repl, text)

    def fix_separators(self, text: str, fld: str) -> str:
        if fld == MORPHOLOGY:
            text = re.sub(
                r"([^\s,;]+)\s*;\s*",
                lambda m: self._log_semicolon(m, fld),
                text,
            )
            text = self._sub(
                rf"(?<![\w./-])(?P<a>{_LOOSE_MORPH})\s+(?=(?P<b>\d{{4}})\b)",
                text, fld, "missing_comma",
            )
            text = self._sub(
                rf"(?<![\w./-])(?P<a>{_LOOSE_MORPH})\s+and\s+(?=(?P<b>\d{{4}}(?:/\d)?)\b)",
                text, fld, "and_to_comma",
            )
        text = self._sub(
            rf"(?<![\w.-])(?P<a>{_LOOSE_TOPO})\s+(?=(?P<b>{_LOOSE_TOPO})(?![\w]))",
            text, fld, "missing_comma",
        )
        if fld == TOPOGRAPHY:
            text = self._sub(
                rf"(?<![\w.-])(?P<a>{_LOOSE_TOPO})\s+and\s+(?=(?P<b>{_LOOSE_TOPO})(?![\w]))",
                text, fld, "and_to_comma",
            )
        return text

    def _log_semicolon(self, m: re.Match, fld: str) -> str:
        self.change(fld, m.group(0).strip(), m.group(1) + ",", "semicolon")
        return m.group(1) + ", "

    # -- token rules -------------------------------------------------------

    def fix_topography_token(self, token: str, fld: str) -> str:
        rules = [
            ("double_c", r"^CC(?=\d)", "C"),
            ("trailing_dot", rf"^({_TOPO_SHAPE})\.$", r"\1"),
            ("range_add_c", rf"^({TOPO})-(\d{{2}}(?:\.\d)?)$", r"\1-C\2"),
        ]
        for rule, pattern, repl in rules:
            fixed = re.sub(pattern, repl, token)
            if fixed != token:
                self.change(fld, token, fixed, rule)
                token = fixed
        return token

    def fix_morphology_token(self, token: str, fld: str) -> str:
        fixed = re.sub(rf"^({_LOOSE_MORPH})\.$", r"\1", token)
        if fixed != token:
            self.change(fld, token, fixed, "trailing_dot")
            token = fixed
        m = re.fullmatch(r"(\d{2})(\d{2})(/\d)?-(\d{2})(/\d)?", token)
        if m and int(m.group(4)) > int(m.group(2)):
            fixed = f"{m.group(1)}{m.group(2)}{m.group(3) or ''}-{m.group(1)}{m.group(4)}{m.group(5) or ''}"
            self.change(fld, token, fixed, "short_range")
            token = fixed
        return token

    # -- reading lists -----------------------------------------------------

    def read_items(self, text: str, fld: str, kind: str) -> tuple[list[str], bool, list]:
        """Split on top-level commas, fix and check each item.

        Returns the items, whether every item was readable, and the codes
        that get their own criterion (code, extra excluded_topography).
        """
        items, readable, own, one_digit = [], True, [], []
        for token in _split_top_level(text):
            if kind == "topography":
                token = self.fix_topography_token(token, fld)
                if TOPO_ITEM.match(token):
                    items.append(token)
                elif re.fullmatch(r"C\d(?:-C\d)?", token):
                    one_digit.append(token)  # e.g. C7: reported together below
                    readable = False
                else:
                    self.flag(kind, token, _why(token, kind))
                    readable = False
                continue
            special = self.read_special_morphology(token, fld)
            if special is not None:
                ok, code, excluded = special
                if not ok:
                    readable = False
                elif excluded:
                    own.append((code, excluded))
                else:
                    items.append(code)
                continue
            token = self.fix_morphology_token(token, fld)
            if MORPH_ITEM.match(token):
                items.append(token)
            else:
                self.flag(kind, token, _why(token, kind))
                readable = False
        if one_digit:
            likely = [re.sub(r"C(\d)", r"C0\1", t) for t in one_digit]
            self.result.flags.append(
                f"topography '{', '.join(one_digit)}' not valid ICD-O-3; likely {', '.join(likely)}"
            )
        return items, readable, own

    def read_special_morphology(self, token: str, fld: str) -> tuple[bool, str, list] | None:
        """Morphology items with text that has an agreed reading.

        Returns None when the token is not one of them, else
        (readable, code, excluded_topography for its own criterion).
        """
        m = re.fullmatch(r"(\S+)\s+(?:borderline|bordeline|border line)\s+(?:malignancy|tumour)",
                         token, re.I)
        if m:
            code = m.group(1)
            behaviours = re.findall(r"/(\d)", code)
            if not MORPH_ITEM.match(code):
                self.flag("morphology", token, f"'{code}' is not a valid ICD-O-3 code")
                return False, "", []
            if behaviours and all(b == "1" for b in behaviours):
                self.change(fld, token, code, "borderline_text_dropped")
                return True, code, []
            if not behaviours:
                self.change(fld, token, code, "borderline_note")
                self.result.morphology_note = "borderline"
                return True, code, []
            self.flag("morphology", token, "borderline text with a behaviour other than /1")
            return False, "", []

        m = re.fullmatch(r"(\d{4}/1)\s+this is included\b.*\bnot be included\b.*\bborder ?line",
                         token, re.I | re.S)
        if m:
            code = m.group(1)
            self.change(fld, token, code, "borderline_excluded_from_analyses")
            self.result.morphology_note = "borderline"
            self.result.flags.append(
                "source says included in list but excluded from analyses (borderline)"
            )
            return True, code, []

        m = re.fullmatch(rf"({_LOOSE_MORPH})\s*\(\s*not in\s+([^()]*)\)", token, re.I)
        if m:
            code = self.fix_morphology_token(m.group(1), fld)
            excluded, ok, _ = self.read_items(m.group(2), fld, "topography")
            if not (MORPH_ITEM.match(code) and ok and excluded):
                self.flag("morphology", token, "unreadable exclusion")
                return False, "", []
            self.change(fld, token,
                        f"{code} (own criterion, excluded_topography: {', '.join(excluded)})",
                        "not_in_own_criterion")
            return True, code, excluded
        return None

    def read_sites(self, text: str, fld: str) -> _SiteSpec:
        text = text.strip(" ,")
        spec = _SiteSpec(text=text)
        if not text:
            return spec
        main, excluded_text = text, ""
        m = re.fullmatch(r"all cancers? sites except:?\s*(.*)", text, re.I | re.S)
        if m:
            spec.all_sites, main, excluded_text = True, "", m.group(1)
        else:
            m = re.fullmatch(r"(.*?)\s*\(\s*(?:not in|except)\s+([^()]*)\)", text, re.I | re.S)
            if m and re.search(r"C\d", m.group(2)) and not re.search(r"[a-z]{3,}", m.group(2)):
                main, excluded_text = m.group(1), m.group(2)
        spec.topography, ok_main, _ = self.read_items(main, fld, "topography")
        spec.excluded, ok_excl, _ = self.read_items(excluded_text, fld, "topography")
        spec.readable = ok_main and ok_excl
        return spec

    # -- criteria ----------------------------------------------------------

    def build(self, spec: _SiteSpec, morph_text: str, fld_sites: str) -> None:
        morphology, ok_morph, own = self.read_items(morph_text, MORPHOLOGY, "morphology")
        if not (spec.text or morph_text.strip(" ,")):
            return
        if not (spec.readable and ok_morph):
            self.result.flags.append(f"criterion left out: {_describe(spec, fld_sites)}")
            return
        criteria = []
        # When every code went to its own criterion, no sites-only criterion
        # is built: it would mean "any tumour at these sites".
        if morphology or not morph_text.strip(" ,"):
            criteria.append(self.criterion(spec.topography, spec.excluded, morphology, fld_sites))
        for code, excluded in own:
            criteria.append(self.criterion(spec.topography, spec.excluded + excluded, [code], fld_sites))
        for criterion in criteria:
            if "topography" not in criterion and "morphology" not in criterion:
                self.result.flags.append(f"criterion left out: {_describe(spec, fld_sites)} has no codes")
            else:
                self.result.criteria.append(criterion)

    def criterion(self, topography: list, excluded: list, morphology: list, fld_sites: str) -> dict:
        criterion = {}
        for key, values, fld in (
            ("topography", topography, fld_sites),
            ("excluded_topography", excluded, fld_sites),
            ("morphology", morphology, MORPHOLOGY),
        ):
            values = self.dedupe(values, fld)
            if values:
                criterion[key] = values
        return criterion

    def dedupe(self, values: list[str], fld: str) -> list[str]:
        seen: list[str] = []
        for v in values:
            if v in seen:
                self.change(fld, v, "", "dedupe")
            else:
                seen.append(v)
        return seen


def parse_icdo3(
    topography: str | None,
    morphology: str | None,
    source_row: str = "",
    morphology_note: str | None = None,
) -> Icdo3Result:
    """Turn the two ICD-O-3 cells of one row into criteria, changes and flags.

    >>> parse_icdo3("C34", "8012, 8071-72").criteria
    [{'topography': ['C34'], 'morphology': ['8012', '8071-8072']}]
    """
    p = _Parser(str(source_row))
    topo = p.fix_separators((topography or "").strip(), TOPOGRAPHY)
    morph = p.fix_separators((morphology or "").strip(), MORPHOLOGY)
    topo_spec = p.read_sites(topo, TOPOGRAPHY)

    if not morph:
        if morphology_note:
            # e.g. "no_icdo_code": a topography-only criterion would mean
            # "any tumour at this site", so no criterion is built.
            return p.result
        p.build(topo_spec, "", TOPOGRAPHY)
        return p.result

    prefix, segments = _split_segments(morph)
    if prefix or not segments:
        # When every code sits in a site segment, the topography cell is
        # just the union of the segments: it is checked but not a criterion.
        p.build(topo_spec, prefix, TOPOGRAPHY)
    for head, codes in segments:
        p.build(p.read_sites(head, MORPHOLOGY), codes, MORPHOLOGY)
    return p.result


# -- helpers ---------------------------------------------------------------

_MORPH_CODE_IN_TEXT = re.compile(r"(?<![\w./-])\d{4}(?:/\d+)?(?:-\d{2,4}(?:/\d+)?)?(?![\w])")


def _split_segments(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Split a morphology cell into the unprefixed codes and (sites, codes) segments.

    A segment head is the site text before a ":" (not the ":" of "except:");
    it starts after the last morphology code of the preceding part.

    >>> _split_segments("8000, 8001 C00.0-C00.9: 8090")
    ('8000, 8001', [('C00.0-C00.9', '8090')])
    """
    parts = re.split(r"(?<!except)\s*:\s*", text, flags=re.I)
    if len(parts) == 1:
        return text, []
    codes_and_heads = []
    for part in parts[:-1]:
        last = None
        for last in _MORPH_CODE_IN_TEXT.finditer(part):
            pass
        cut = last.end() if last else 0
        codes_and_heads.append((part[:cut], part[cut:].strip(" ,")))
    prefix = codes_and_heads[0][0]
    segments = []
    for i, (_, head) in enumerate(codes_and_heads):
        codes = codes_and_heads[i + 1][0] if i + 1 < len(codes_and_heads) else parts[-1]
        segments.append((head, codes))
    return prefix.strip(" ,"), segments


def _split_top_level(text: str) -> list[str]:
    """Split on commas that are not inside brackets; drop empty items."""
    items, depth, current = [], 0, ""
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(depth - 1, 0)
        if ch == "," and depth == 0:
            items.append(current)
            current = ""
        else:
            current += ch
    items.append(current)
    return [i.strip() for i in items if i.strip()]


def _why(token: str, kind: str) -> str:
    if kind == "topography" and re.fullmatch(r"\d{2}(\.\d)?(-C?\d{2}(\.\d)?)?", token):
        return "topography code without C"
    if re.fullmatch(r"-\s*\d{4}(/\d)?", token):
        return "range without a start"
    if re.search(r"\d{4}/\d{2,}", token):
        return "behaviour code with more than one digit"
    if re.search(r"[A-Za-z]{2,}", token):
        return "free text"
    return "not a valid ICD-O-3 code"


def _describe(spec: _SiteSpec, fld: str) -> str:
    if fld == TOPOGRAPHY:
        return "main criterion"
    short = spec.text if len(spec.text) <= 40 else spec.text[:39] + "…"
    return f"segment '{short}'"
