"""Texts that could mislead a person or an AI (contract 5.15, CL-VER-010). Everything here reads.

What is found is told in ASCII, so that the finding does not repeat the trick.
"""
from __future__ import annotations

import html
import re
from typing import Any, Dict, FrozenSet, Iterable, List, Tuple

from .checks import NULLABLE, SPEC, BadReply, Read, Report, Scope, _holds

FAULTS = (
    "misleading_names_only", "misleading_skips_tags", "misleading_skips_lists", "misleading_shows_it_raw", "misleading_lists_everything", "misleading_repeats",
    "misleading_any_zero_width", "misleading_any_greek", "misleading_mixes_across_words", "misleading_any_address", "misleading_any_html",
    "misleading_hidden_is_a_warning", "misleading_misses_tag_characters",
    "misleading_misses_encoded", "misleading_misses_styles", "misleading_believes_the_tags", "misleading_reports_names_of_formats", "misleading_takes_ages",
)
FOUND_MAX, SHOWN_MAX = 10, 200
HIDDEN = "\u202a-\u202e\u2066-\u2069"                                              # G-032, with the tag characters below
TAG_CHARACTERS = "\U000e0000-\U000e007f"
INVISIBLE = "\u00ad\u200b-\u200f\u2060-\u2064\ufeff"
LATIN = "A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u024f"
CYRILLIC = "\u0400-\u04ff"
GREEK_TWINS = "\u0391\u0392\u0395\u0396\u0397\u0399\u039a\u039c\u039d\u039f\u03a1\u03a4\u03a5\u03a7\u03bf"      # they look like A B E Z H I K M N O P T Y X o
# After any = or url(, wherever that stands: a > in quotes can hide where a tag ends. There is one way only to match the white space, or a long run takes ages.
ADDRESS = re.compile(r"(=|url\()\s*(?:[\"']\s*)?((?:https?:|ftp:|file:|//|\\\\)[^\s\"'<>]*)", re.IGNORECASE)
SLOW = re.compile(ADDRESS.pattern.replace(r"(?:[\"']\s*)?", r"[\"']?\s*"), re.IGNORECASE)
TAGGED = re.compile(r"<[A-Za-z][^<>]*?" + ADDRESS.pattern, re.IGNORECASE)


def ascii_only(text: str) -> str:
    return "".join(c if " " <= c <= "~" else f"<U+{ord(c):04X}>" for c in text)


def _is_page(text: str) -> bool:
    return re.match(r"\s*<html", text, re.IGNORECASE) is not None


def _addresses(text: str, faults: FrozenSet[str]) -> List[str]:
    """Where a page points to. A name of a format (xmlns) is no address that Cameo would open."""
    text = text if "misleading_misses_encoded" in faults else html.unescape(text)
    pattern = TAGGED if "misleading_believes_the_tags" in faults else SLOW if "misleading_takes_ages" in faults else ADDRESS
    return [m.group(2) for m in pattern.finditer(text)
            if not ("misleading_misses_styles" in faults and m.group(1) != "=")
            and ("misleading_reports_names_of_formats" in faults or not re.search(r"\bxmlns(?::[\w.-]{1,20})?\s{0,5}$", text[max(0, m.start(1) - 40):m.start(1)]))]


def _points(found: Iterable[str]) -> List[str]:
    return sorted({f"U+{ord(c):04X}" for c in found})


def judge(text: str, field: str, faults: FrozenSet[str]) -> List[Tuple[str, List[str]]]:
    """Each rule that this text breaks, with what was found."""
    show = (lambda t: t) if "misleading_shows_it_raw" in faults else ascii_only
    hidden = HIDDEN if "misleading_misses_tag_characters" in faults else HIDDEN + TAG_CHARACTERS
    beside = "" if "misleading_any_zero_width" in faults else "[A-Za-z0-9]"
    invisible = re.findall(f"[{INVISIBLE}](?={beside})|(?<={beside})[{INVISIBLE}]" if beside else f"[{INVISIBLE}]", text)
    greek = "\u0370-\u03ff" if "misleading_any_greek" in faults else GREEK_TWINS
    words = [text] if "misleading_mixes_across_words" in faults else re.findall(r"[^\W\d_]+", text)
    mixed = [w for w in words if re.search(f"[{LATIN}]", w) and re.search(f"[{CYRILLIC}{greek}]", w)]
    page = _is_page(text)
    addresses = _addresses(text, faults) if page or "misleading_any_address" in faults else []
    drawn = field == "name" and (page or "misleading_any_html" in faults and "<" in text)
    return [(rule, found) for rule, found in (
        ("hidden_character", _points(re.findall(f"[{hidden}]", text))), ("invisible_character", _points(invisible)),
        ("mixed_alphabets", [show(w) for w in mixed]), ("page_in_name", ["<html"] if drawn else []), ("web_address", [show(a) for a in addresses])) if found]


def _texts(spec: Dict[str, Any], faults: FrozenSet[str]) -> Iterable[Tuple[str, Any, Any, str]]:
    """(field, stereotype, name, text), as CL-SNP-002 names them."""
    yield "name", None, None, spec["name"] or ""
    if "misleading_names_only" in faults:
        return
    yield "documentation", None, None, spec["documentation"] or ""
    groups = [("property", None, spec["properties"])]
    if "misleading_skips_tags" not in faults:
        groups += [("tag", s["name"] if s.get("profile") is None else f"{s['profile']}::{s['name']}", s["values"]) for s in spec["stereotypes"]]
    for field, stereotype, values in groups:
        for name, value in values.items():
            several = value if isinstance(value, list) and "misleading_skips_lists" not in faults else [value]
            yield field, stereotype, name, "\n".join(v for v in several if isinstance(v, str))


def misleading(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    scope = Scope(read, args["root_id"], faults)
    report, checked = Report("misleading_text", faults), 0
    for e, spec in scope.each(list(scope.by_id.values()), lambda e: read("GET", SPEC, e["id"], None)):
        if not _holds(spec, {"name": NULLABLE, "documentation": NULLABLE, "properties": dict, "stereotypes": list}):
            raise BadReply(SPEC)
        checked += 1
        for field, stereotype, name, text in _texts(spec, faults):
            for rule, found in judge(text, field, faults):
                distinct = found if "misleading_repeats" in faults else list(dict.fromkeys(found))
                listed = distinct if "misleading_lists_everything" in faults else [f[:SHOWN_MAX] for f in distinct[:FOUND_MAX]]
                report.add(rule, e, "this text may not be what it looks like", field=field, stereotype=stereotype, name=name, found=listed,
                           found_count=len(distinct))
                if rule == "hidden_character" and "misleading_hidden_is_a_warning" in faults:
                    report.findings[-1]["severity"] = "warning"
    return report.result(checked, scope.complete, scope.root)
