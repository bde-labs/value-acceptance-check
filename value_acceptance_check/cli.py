import sys
from typing import List

from .checks import evaluate
from .model import MAX_BYTES, InputError, load_rows
from .rules import MONTH_RULES

USAGE = "error: expected [--month-rule calendar|days120] CASEFILES_CSV"


def read(path: str) -> bytes:
    try:
        with open(path, "rb") as fh:
            data: bytes = fh.read(MAX_BYTES + 1)
    except OSError:
        raise InputError("cannot read file")
    return data


def main(argv: List[str]) -> int:
    rule = "calendar"
    names: List[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--month-rule" and i + 1 < len(argv) and argv[i + 1] in MONTH_RULES:
            rule = argv[i + 1]
            i += 1
        elif a == "" or a.startswith("--"):
            sys.stderr.write(USAGE + chr(10))
            return 2
        else:
            names.append(a)
        i += 1
    if len(names) != 1:
        sys.stderr.write(USAGE + chr(10))
        return 2
    path = names[0]
    try:
        rows = load_rows(read(path))
    except InputError as exc:
        sys.stderr.write("error: %s: %s" % (path, exc) + chr(10))
        return 2
    lines: List[str] = []
    for r in rows:
        for code, text in evaluate(r, rule):
            lines.append("%s %s %s error: %s" % (path, r.casefile_id, code, text))
    lines.append("rows: %d, findings: %d" % (len(rows), len(lines)))
    sys.stdout.write("".join(x + chr(10) for x in lines))
    return 1 if len(lines) > 1 else 0


def main_cli() -> int:
    """Console-script entry point: run main() on the process arguments."""
    return main(sys.argv[1:])
