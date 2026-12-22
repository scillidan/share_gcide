#!/usr/bin/env python3
"""Build dictionary releases from an upstream source or a Tabfile.

The same entry point is used by `just gen` and GitHub Actions. Outputs default
to dist/; Actions passes --out . to keep the existing release asset layout.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORMATS = ("stardict", "sdcv", "dictd", "yomichan", "aard2")
PLATFORM_SKIP = {"aard2"} if sys.platform == "win32" else set()
DESCRIPTION = (
    "The GNU Collaborative International Dictionary of English (GCIDE) | Copyright (C) "
    "1992-2021 Patrick J. Cassidy; Copyright (C) 2012-2024 Sergey Poznyakoff | Licensed under "
    "GNU General Public License version 3 or (at your option) any later version "
    "(GPL-3.0-or-later) | Source: https://gcide.gnu.org.ua/"
)


def log(message: str) -> None:
    print(f"[build] {message}", flush=True)


def resolve(value: str) -> Path:
    return Path(value).expanduser().resolve()


def pyglossary() -> str:
    exe = Path(sys.executable).with_name(
        "pyglossary.exe" if sys.platform == "win32" else "pyglossary"
    )
    return str(exe) if exe.is_file() else (shutil.which("pyglossary") or "")


def set_description(stem: Path) -> None:
    path = Path(f"{stem}.ifo")
    if not path.is_file():
        return
    head, marker, _ = path.read_text(encoding="utf-8").rpartition("description=")
    if marker:
        path.write_text(
            f"{head}{marker}{DESCRIPTION}\n", encoding="utf-8", newline="\n"
        )


def convert(
    source: Path,
    target: Path,
    read_format: str,
    write_format: str,
    name: str,
    read_options: tuple[str, ...] = (),
    write_options: tuple[str, ...] = (),
) -> None:
    exe = pyglossary()
    if not exe:
        raise SystemExit("pyglossary not found; run `just setup` first")
    command = [
        exe,
        str(source),
        str(target),
        f"--read-format={read_format}",
        f"--write-format={write_format}",
        f"--name={name}",
    ]
    command += [f"--read-options={value}" for value in read_options]
    command += [f"--write-options={value}" for value in write_options]
    subprocess.run(command, cwd=ROOT, check=True)
    set_description(target)


def copy(source: Path, target: Path) -> None:
    if source != target:
        shutil.copyfile(source, target)


def zip_into(target: Path, stem: Path, extensions: tuple[str, ...]) -> None:
    files = [Path(f"{stem}{extension}") for extension in extensions]
    missing = [path.name for path in files if not path.is_file()]
    if extensions == (".ifo", ".idx", ".syn", ".dict", ".dict.dz"):
        missing = [
            name for name in missing if not name.endswith((".syn", ".dict", ".dict.dz"))
        ]
        if not any(path.is_file() for path in files[-2:]):
            missing.append(f"{stem.name}.dict[.dz]")
    if extensions == (".index", ".dict", ".dict.dz"):
        missing = [name for name in missing if not name.endswith((".dict", ".dict.dz"))]
        if not any(path.is_file() for path in files[-2:]):
            missing.append(f"{stem.name}.dict[.dz]")
    if missing:
        raise SystemExit(f"missing output files: {', '.join(missing)}")
    existing = [path for path in files if path.is_file()]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in existing:
            archive.write(path, arcname=path.name)
    log(target.name)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("source", help="upstream source or Tabfile")
    parser.add_argument("--version", required=True)
    parser.add_argument("--name", required=True, help="dictionary bookname")
    parser.add_argument("--prefix", required=True, help="release filename prefix")
    parser.add_argument("--read-format", default="Tabfile")
    parser.add_argument("--read-option", action="append", default=[])
    parser.add_argument(
        "--stardict-format",
        choices=("Stardict", "StardictMergeSyns"),
        default="Stardict",
    )
    parser.add_argument(
        "--format",
        default="",
        help='semicolon-separated formats (default: all), e.g. "stardict;sdcv"',
    )
    parser.add_argument(
        "--no-format", action="store_true", help="source is already formatted"
    )
    parser.add_argument(
        "--out", default="dist", help="output directory (default: dist)"
    )
    args = parser.parse_args()

    source = resolve(args.source)
    if not source.exists():
        raise SystemExit(f"source not found: {source}")
    formats = (
        [value.strip().lower() for value in args.format.split(";") if value.strip()]
        if args.format
        else list(FORMATS)
    )
    unknown = [value for value in formats if value not in FORMATS]
    if unknown:
        raise SystemExit(f"unknown format(s): {', '.join(unknown)}")
    skipped = [value for value in formats if value in PLATFORM_SKIP]
    formats = [value for value in formats if value not in PLATFORM_SKIP]
    for value in skipped:
        log(f"SKIPPED {value}: PyICU is unavailable on Windows")
    if not formats:
        raise SystemExit("no formats to build")

    log(f"version {args.version} | {args.name} | {', '.join(formats)}")
    out = resolve(args.out)
    out.mkdir(parents=True, exist_ok=True)
    raw = out / f"_{args.prefix}.txt"
    formatted = out / f"_{args.prefix}-formatted.txt"
    ansi = out / f"_{args.prefix}-formatted-html2ansi.txt"

    if args.no_format:
        if args.read_format != "Tabfile":
            raise SystemExit("--no-format requires --read-format=Tabfile")
        copy(source, formatted)
    else:
        if args.read_format == "Tabfile":
            copy(source, raw)
        else:
            convert(
                source,
                raw,
                args.read_format,
                "Tabfile",
                args.name,
                tuple(args.read_option),
            )
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "text_format.py"),
                str(raw),
                str(formatted),
            ],
            cwd=ROOT,
            check=True,
        )

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "html_to_ansi.py"),
            str(formatted),
            str(ansi),
        ],
        cwd=ROOT,
        check=True,
    )

    with tempfile.TemporaryDirectory(prefix=".build-", dir=out) as tmpdir:
        tmp = Path(tmpdir)
        if "stardict" in formats:
            label = (
                "stardict-mergesyns"
                if args.stardict_format == "StardictMergeSyns"
                else "stardict"
            )
            stem = tmp / f"{args.prefix}-{label}"
            convert(formatted, stem, "Tabfile", args.stardict_format, args.name)
            zip_into(
                out / f"{stem.name}.zip",
                stem,
                (".ifo", ".idx", ".syn", ".dict", ".dict.dz"),
            )
        if "sdcv" in formats:
            stem = tmp / f"{args.prefix}-sdcv"
            convert(ansi, stem, "Tabfile", args.stardict_format, args.name)
            zip_into(
                out / f"{stem.name}.zip",
                stem,
                (".ifo", ".idx", ".syn", ".dict", ".dict.dz"),
            )
        if "dictd" in formats:
            stem = tmp / f"{args.prefix}-dictd"
            convert(
                ansi,
                stem,
                "Tabfile",
                "DictOrg",
                args.name,
                write_options=("dictzip=true",),
            )
            zip_into(out / f"{stem.name}.zip", stem, (".index", ".dict", ".dict.dz"))
        if "yomichan" in formats:
            target = out / f"{args.prefix}-yomichan.zip"
            convert(formatted, target, "Tabfile", "Yomichan", args.name)
            log(target.name)
        if "aard2" in formats:
            target = out / f"{args.prefix}-aard2.slob"
            convert(formatted, target, "Tabfile", "Aard2Slob", args.name)
            log(target.name)

    log(f"done -> {out}")


if __name__ == "__main__":
    main()
