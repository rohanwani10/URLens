"""Nontransitional UTS #46 mapping and RFC 5892/5893 label checks.

Unicode 18 mapping and joining data come from generate_unicode.py.
Normalization and character properties use the interpreter's Unicode database.
"""

import json
import unicodedata as ud
from bisect import bisect_right
from pathlib import Path

_starts, _status, _replacement, _joining = json.loads(
    Path(__file__).with_name("unicode18.json").read_text("ascii")
)


def remap(raw: str) -> str:
    if raw.isascii():
        return raw.lower()
    output = []
    for c in raw:
        i = bisect_right(_starts, ord(c)) - 1
        status = _status[i]
        if status == "X":
            raise UnicodeError("disallowed code point")
        if status != "I":
            output.append(_replacement[i] if status == "M" else c)
    return ud.normalize("NFC", "".join(output))


def check_bidi(label: str) -> None:
    directions = [ud.bidirectional(c) for c in label]
    rtl = directions[0] in {"R", "AL"}
    if not rtl and directions[0] != "L":
        raise UnicodeError("invalid first direction")
    terminal = {"R", "AL", "EN", "AN"} if rtl else {"L", "EN"}
    allowed = terminal | {"ES", "CS", "ET", "ON", "BN", "NSM"}
    # Trailing nonspacing marks inherit the preceding character's direction.
    while directions[-1] == "NSM":
        directions.pop()
    if directions[-1] not in terminal or not set(directions) <= allowed:
        raise UnicodeError("invalid label direction")
    if "EN" in directions and "AN" in directions:
        raise UnicodeError("mixed numeral classes")


def valid_joiner(label: str, i: int) -> bool:
    if i and ud.combining(label[i - 1]) == 9:  # Virama permits either joiner.
        return True
    if label[i] == "\u200d":
        return False

    def adjacent(direction: int, types: str) -> bool:
        j = i + direction
        while 0 <= j < len(label):
            cp = ord(label[j])
            if bisect_right(_joining["T"], cp) % 2 == 0:
                return any(bisect_right(_joining[t], cp) % 2 for t in types)
            j += direction
        return False

    return adjacent(-1, "LD") and adjacent(1, "RD")
