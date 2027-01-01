# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Convert a formatted HTML Tabfile to an ANSI Tabfile for sdcv/dictd."""

import argparse
import html
import re
from pathlib import Path

BR = re.compile(r"<br\s*/?>", re.IGNORECASE)
LINK = re.compile(r"<a\b[^>]*>(.*?)</a>", re.IGNORECASE | re.DOTALL)
TABLE_ROW = re.compile(r"</?(?:table|tr)(?:\s[^>]*)?>", re.IGNORECASE)
TABLE_CELL = re.compile(r"</?(?:td|th)(?:\s[^>]*)?>", re.IGNORECASE)
TAG = re.compile(r"</?[a-zA-Z][^>]*>")

REPLACEMENTS = {
    '<span class="mirror">d</span>': "d",
    '<span style="color:green;">': "\033[32m",
    '<span style="color:blue;">': "\033[34m",
    '<span style="color: #47A">': "\033[32m",
    '<font style="color:red;">': "\033[31m",
    '<font style="color:blue;">': "\033[34m",
    '<font style="color:green;">': "\033[32m",
    '<font class="pos grammar" color="green">': "\033[32m",
    "</font>": "\033[0m",
    "</span>": "\033[0m",
    "<small>": "\033[2m",
    "</small>": "\033[0m",
    "<b>": "\033[1m",
    "</b>": "\033[22m",
    "<strong>": "\033[1m",
    "</strong>": "\033[22m",
    "<i>": "\033[3m",
    "</i>": "\033[23m",
    "<u>": "\033[4m",
    "</u>": "\033[0m",
    "<sup>": "\033[38;5;143m",
    "</sup>": "\033[0m",
    "<sub>": "\033[38;5;143m",
    "</sub>": "\033[0m",
    "<blockquote>": "    ",
    "</blockquote>": "",
    "<p>": r"\n",
    "</p>": "",
    "<hr/>": r"\n",
}


def convert(text: str) -> str:
    """Keep Unicode data intact and strip every otherwise unhandled HTML tag."""
    text = BR.sub(lambda _: r"\n", text)
    text = TABLE_ROW.sub(lambda _: r"\n", text)
    text = TABLE_CELL.sub(" ", text)
    text = LINK.sub(lambda match: f"\033[4;34m{match.group(1)}\033[0m", text)
    for source, target in REPLACEMENTS.items():
        text = text.replace(source, target)
    # Unknown/opening-only tags must not leak into terminal dictionaries.
    return html.unescape(TAG.sub("", text))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_file")
    parser.add_argument("output_file")
    args = parser.parse_args()
    source = Path(args.input_file)
    target = Path(args.output_file)
    with open(target, "w", encoding="utf-8", newline="\n") as f:
        f.write(convert(source.read_text(encoding="utf-8")))
    print(f"Conversion completed: {source} to {target}")


if __name__ == "__main__":
    main()
