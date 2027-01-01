# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Set StarDict's description from GCIDE, the source version and a Markdown source."""

import argparse
import re
from pathlib import Path

BOOKNAME = "GCIDE"
DEFAULT_MD = Path(__file__).resolve().parent.parent / "data" / "description.md"


def make_description(version: str, markdown: Path = DEFAULT_MD) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", version):
        raise ValueError(f"invalid source version: {version!r}")
    body = " ".join(markdown.read_text(encoding="utf-8").split())
    if not body:
        raise ValueError(f"empty description source: {markdown}")
    return f"{BOOKNAME} {version} | {body}"


def patch_ifo(ifo: Path, version: str, markdown: Path = DEFAULT_MD) -> None:
    description = make_description(version, markdown)
    lines = ifo.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        if line.startswith("description="):
            lines[index] = f"description={description}"
            break
    else:
        lines.append(f"description={description}")
    ifo.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ifo", type=Path)
    parser.add_argument("version")
    parser.add_argument("markdown", type=Path, nargs="?", default=DEFAULT_MD)
    args = parser.parse_args()
    try:
        patch_ifo(args.ifo, args.version, args.markdown)
    except (OSError, UnicodeError, ValueError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
