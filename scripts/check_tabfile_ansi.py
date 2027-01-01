# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Validate an ANSI Tabfile (--source gnu|firedict) and check it against source HTML."""

import argparse
import re
from pathlib import Path

from check_tabfile import Issue, base_issues, format_issues, read_lf, split_raw_lines
from firedict_gen_tabfile_ansi import process_text as firedict_ansi
from gen_tabfile_ansi import convert as gnu_ansi

SGR = re.compile(r"\x1b\[[0-?]*[ -/]*m")
TAG = re.compile(r"</?[a-zA-Z][^>]*>")


def sgr_issues(lines: list[str]) -> list[Issue]:
    issues = []
    for number, line in enumerate(lines, 1):
        if SGR.sub("", line).find("\x1b") != -1:
            issues.append(
                Issue(number, "ansi-escape", "malformed or non-SGR ANSI escape")
            )
    return issues


def gnu_issues(ansi_text: str, html_text: str) -> list[Issue]:
    issues = [
        Issue(i.line, f"html:{i.category}", i.detail)
        for i in base_issues(html_text, allow_ansi=False)
    ]
    issues += base_issues(ansi_text, allow_ansi=True)
    for number, line in enumerate(split_raw_lines(ansi_text), 1):
        match = TAG.search(line)
        if match:
            issues.append(
                Issue(number, "html-tag", f"unconverted HTML tag {match.group(0)!r}")
            )
    issues += sgr_issues(split_raw_lines(ansi_text))
    expected = gnu_ansi(html_text)
    if expected != ansi_text:
        exp_lines = split_raw_lines(expected)
        got_lines = split_raw_lines(ansi_text)
        if len(exp_lines) != len(got_lines):
            issues.append(
                Issue(
                    1,
                    "roundtrip-lines",
                    f"expected {len(exp_lines)} lines, got {len(got_lines)}",
                )
            )
        for number, (exp, got) in enumerate(zip(exp_lines, got_lines), 1):
            if exp != got:
                issues.append(
                    Issue(number, "roundtrip", f"expected {exp!r}, got {got!r}")
                )
                break
    return sorted(issues, key=lambda issue: issue.line)


def firedict_issues(ansi_text: str, html_text: str) -> list[Issue]:
    issues = [
        Issue(i.line, f"html:{i.category}", i.detail)
        for i in base_issues(html_text, allow_ansi=False)
    ]
    lines = split_raw_lines(ansi_text)
    entries = 0
    for number, line in enumerate(lines, 1):
        if "\r" in line:
            issues.append(Issue(number, "crlf", "carriage return (CR) in line"))
        if line.startswith("#"):
            continue
        if "\t" not in line:
            # Original firedict_html2ansi.py turns <br> into a real newline, so
            # continuation lines (occasionally blank) are part of an entry.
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
    if entries == 0:
        issues.append(Issue(1, "no-entries", "ANSI Tabfile has no dictionary entries"))
    issues += sgr_issues(lines)
    expected = firedict_ansi(html_text)
    if expected != ansi_text:
        exp_lines = split_raw_lines(expected)
        got_lines = lines
        if len(exp_lines) != len(got_lines):
            issues.append(
                Issue(
                    1,
                    "roundtrip-lines",
                    f"expected {len(exp_lines)} lines, got {len(got_lines)}",
                )
            )
        for number, (exp, got) in enumerate(zip(exp_lines, got_lines), 1):
            if exp != got:
                issues.append(
                    Issue(number, "roundtrip", f"expected {exp!r}, got {got!r}")
                )
                break
    return sorted(issues, key=lambda issue: issue.line)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tabfile", type=Path, help="ANSI Tabfile")
    parser.add_argument("html_tabfile", type=Path, help="source HTML Tabfile")
    parser.add_argument("--source", required=True, choices=("gnu", "firedict"))
    args = parser.parse_args()
    try:
        ansi_text = read_lf(args.tabfile)
        html_text = read_lf(args.html_tabfile)
    except (OSError, UnicodeError) as error:
        raise SystemExit(str(error)) from error
    if args.source == "gnu":
        issues = gnu_issues(ansi_text, html_text)
    else:
        issues = firedict_issues(ansi_text, html_text)
    if issues:
        raise SystemExit(format_issues(issues, args.tabfile))
    print(f"OK: {args.tabfile}")


if __name__ == "__main__":
    main()
