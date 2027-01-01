# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Validate HTML Tabfile structure and LF-only encoding for either GCIDE source."""

import argparse
from pathlib import Path
from typing import NamedTuple


class Issue(NamedTuple):
    line: int
    category: str
    detail: str


def read_lf(path: Path) -> str:
    with open(path, "rb") as f:
        data = f.read()
    return data.decode("utf-8")


def split_raw_lines(text: str) -> list[str]:
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def base_issues(text: str, *, allow_ansi: bool = False) -> list[Issue]:
    issues: list[Issue] = []
    entries = 0
    for number, line in enumerate(split_raw_lines(text), 1):
        if "\r" in line:
            issues.append(Issue(number, "crlf", "carriage return (CR) in line"))
        if line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) != 2:
            issues.append(
                Issue(
                    number,
                    "entry-fields",
                    f"expected 2 tab-separated fields, got {len(fields)}",
                )
            )
        elif not all(field.strip() for field in fields):
            issues.append(
                Issue(number, "entry-empty", "headword or definition is blank")
            )
        else:
            entries += 1
        if not allow_ansi and "\x1b" in line:
            issues.append(Issue(number, "ansi-escape", "ANSI ESC in HTML Tabfile"))
    if entries == 0:
        issues.append(Issue(1, "no-entries", "Tabfile has no dictionary entries"))
    return sorted(issues, key=lambda issue: issue.line)


def format_issues(issues: list[Issue], path: Path | None = None) -> str:
    lines = []
    for issue in issues:
        prefix = f"{path}:{issue.line}" if path is not None else f"line {issue.line}"
        lines.append(f"{prefix}: [{issue.category}] {issue.detail}")
    return "\n".join(lines)


def find_issues(text: str) -> list[Issue]:
    return base_issues(text, allow_ansi=False)


def check(text: str) -> None:
    issues = find_issues(text)
    if issues:
        raise ValueError(format_issues(issues))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tabfile", type=Path)
    args = parser.parse_args()
    try:
        text = read_lf(args.tabfile)
    except (OSError, UnicodeError) as error:
        raise SystemExit(f"{args.tabfile}: {error}") from error
    issues = find_issues(text)
    if issues:
        raise SystemExit(format_issues(issues, args.tabfile))
    print(f"OK: {args.tabfile}")


if __name__ == "__main__":
    main()
