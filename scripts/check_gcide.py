# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Fixed-sample and negative checks for both GCIDE pipelines (GNU and FireDict)."""

import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, f"cannot load {path}"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sys.path.insert(0, str(SCRIPTS))
gen_tabfile = load_module("gen_tabfile", SCRIPTS / "gen_tabfile.py")
gnu_ansi = load_module("gen_tabfile_ansi", SCRIPTS / "gen_tabfile_ansi.py")
firedict_fmt = load_module("firedict_gen_tabfile", SCRIPTS / "firedict_gen_tabfile.py")
firedict_ansi = load_module(
    "firedict_gen_tabfile_ansi", SCRIPTS / "firedict_gen_tabfile_ansi.py"
)
check_html = load_module("check_tabfile", SCRIPTS / "check_tabfile.py")
check_ansi = load_module("check_tabfile_ansi", SCRIPTS / "check_tabfile_ansi.py")
gen_patch = load_module("gen_patch", SCRIPTS / "gen_patch.py")


def git_bash() -> str:
    for candidate in (
        r"E:\Scoop\apps\git\current\bin\bash.exe",
        r"C:\Program Files\Git\bin\bash.exe",
    ):
        if Path(candidate).is_file():
            return candidate
    import shutil

    exe = shutil.which("bash")
    assert exe and "System32" not in exe, f"Git Bash not found (got {exe!r})"
    return exe


BASH = git_bash()


def run_py(script: str, *args: str, cwd: Path | None = None):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *map(str, args)],
        cwd=cwd or ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def check_gnu_text_rules() -> None:
    p = gen_tabfile.process_definition
    # Pinned outputs from 503ffaa^:scripts/text_format.py (incl. <name/ -> char + '>').
    assert p("<alpha/> and <beta/>, <cced/>") == "α> and β>, Ç>"
    assert p("<nbsp/>x<dagger/>") == ">x†>"
    assert p("<frac12/> <frac34/>") == "¹⁄₂> ³⁄₄>"
    assert p("<frac1x2/> <frac123/>") == "¹⁄₂> ¹⁄₂₃>"
    assert p("a <plus/> b") == "a <plus/> b"
    assert p("<pos>n.</pos> word") == "<small>(n.)</small> word"
    assert p("<mhw>{ab}</mhw> <bold>x</bold> <i>y</i>") == "[ab] <b>x</b> <i>y</i>"
    assert (
        p("<ref>see</ref> <syn>syn</syn>")
        == '<span style="color:blue;">see</span> <small>syn</small>'
    )
    assert p("<def>A</def> <plain>x</plain> <q>hi</q>") == 'A x "hi"'
    assert (
        p("<bio>life</bio> <rj>1</rj>")
        == "<blockquote>life</blockquote> <small>1</small>"
    )
    assert p("a<nul>e</nul>f\x01g&amp;h") == "afg&h"
    assert p("first <p>2. second") == "first<br>2. second"
    assert p("<p>1. first</p> <p>2. second</p>") == "<br>1. first<br>2. second"
    assert p("   ") == "[empty definition]"
    assert gen_tabfile.match_chars("'a") == "ἀ"
    raw = (
        "<p><ent>apple</ent><br/>first line\nsecond line\n<p><ent>pear</ent><br>def p\n"
    )
    entries = gen_tabfile.parse_entries_raw(raw)
    assert len(entries) == 2 and entries[0][0] == "apple" and entries[1][0] == "pear", (
        entries
    )


def check_gnu_ansi_rules() -> None:
    c = gnu_ansi.convert
    assert (
        c('<span style="color:green;">g</span><span style="color:blue;">b</span>')
        == "\x1b[32mg\x1b[0m\x1b[34mb\x1b[0m"
    )
    assert (
        c('<span class="mirror">d</span><sup>2</sup><sub>i</sub>')
        == "d\x1b[38;5;143m2\x1b[0m\x1b[38;5;143mi\x1b[0m"
    )
    assert c("<p>line<br />next<hr/>") == "\\nline\\nnext\\n"
    assert c("<blockquote>q</blockquote><small>s</small>") == "    q\x1b[2ms\x1b[0m"
    assert c('<a href="https://example.test">link</a>') == "\x1b[4;34mlink\x1b[0m"
    assert c("<table><tr><td>a</td><td>b</td></tr></table>") == "\\n\\n a  b \\n\\n"
    assert c("literal C:\\path\\u02c8") == "literal C:\\path\\u02c8"
    assert c("&lt;literal&gt;") == "<literal>"
    assert c("<font style='color:red;'>x</font><unknown>y</unknown>") == "x\x1b[0my"


def check_firedict_text_rules() -> None:
    t = firedict_fmt.transform
    assert t("word -- sense") == "word <br />sense"
    assert t("<small>pos</small>") == "--pos"
    assert t('<b style="color: #00b">head</b>') == "head"
    assert t('<span style="color: 33a">x</span>') == "x"
    assert t('<span style="color: #a00">x</span>') == "<i>x</i>"
    assert t('<i style="color: #a00">x</i>') == "<i>x</i>"
    assert (
        t('<span style="color: #33f">x</span><i style="color: #33f">y</i>')
        == "<i>x</i><i>y</i>"
    )
    assert t("<br /><br />rest\n   indented") == "<br />rest\nindented"

    pa = firedict_ansi.process_text
    assert pa("a<br />b") == "a\nb"
    assert pa("<small>pos</small>") == "\x1b[2mpos\x1b[0m"
    assert pa('<b style="color: #00b">h</b>') == "\x1b[1m\x1b[34mh\x1b[0m"
    assert pa("<b>h</b>") == "\x1b[1mh\x1b[0m"
    assert (
        pa('<span style="color: #33A">x</span><span style="color: #a00">y</span>')
        == '<span style="color: #33A">x\x1b[0m\x1b[31my\x1b[0m'
    )
    assert (
        pa('<span style="color: #8b4513">z</span><span style="color: #fff">w</span>')
        == "\x1b[31mz\x1b[0mw\x1b[0m"
    )
    assert (
        pa('<i style="color: #a00">a</i><i style="color: #33f">b</i><i>c</i>')
        == "\x1b[3m\x1b[31ma\x1b[0m\x1b[3m\x1b[34mb\x1b[0m\x1b[3mc\x1b[0m"
    )


def check_tabfile_contracts(tmp: Path) -> None:
    gnu_html = "alpha\t<b>one</b><br>two\nbeta\tdefinition\n"
    fd_html = "#\n##name=GCIDE\nalpha\t<small>n.</small> one<br />\n"
    assert check_html.find_issues(gnu_html) == []
    assert check_html.find_issues(fd_html) == []

    bad_html = [
        "",
        "##name=only\n",
        "a\tb\r\nc\td\n",
        "no-tab-line\n",
        "a\tb\tc\n",
        "\tdefinition\n",
        "head\t \n",
        "a\t\x1b[31mred\x1b[0m\n",
    ]
    for i, text in enumerate(bad_html):
        path = tmp / f"bad_html_{i}.txt"
        path.write_bytes(text.encode("utf-8"))
        r = run_py("check_tabfile.py", path)
        assert r.returncode != 0, f"bad HTML #{i} unexpectedly passed"
    bad_utf8 = tmp / "bad_utf8.txt"
    bad_utf8.write_bytes(b"a\t\xff\xfe\n")
    assert run_py("check_tabfile.py", bad_utf8).returncode != 0

    good_gnu_ansi = gnu_ansi.convert(gnu_html)
    gnu_html_path = tmp / "gnu_html.txt"
    gnu_ansi_path = tmp / "gnu_ansi.txt"
    gnu_html_path.write_bytes(gnu_html.encode("utf-8"))
    gnu_ansi_path.write_bytes(good_gnu_ansi.encode("utf-8"))
    assert (
        run_py(
            "check_tabfile_ansi.py", gnu_ansi_path, gnu_html_path, "--source", "gnu"
        ).returncode
        == 0
    )

    good_fd_ansi = firedict_ansi.process_text(fd_html)
    fd_html_path = tmp / "fd_html.txt"
    fd_ansi_path = tmp / "fd_ansi.txt"
    fd_html_path.write_bytes(fd_html.encode("utf-8"))
    fd_ansi_path.write_bytes(good_fd_ansi.encode("utf-8"))
    assert (
        run_py(
            "check_tabfile_ansi.py", fd_ansi_path, fd_html_path, "--source", "firedict"
        ).returncode
        == 0
    )

    bad_gnu_ansi = [
        "alpha\t<b>one</b>\n",  # residual HTML tag
        "alpha\t\x1b[2Jclear\n",  # non-SGR escape
        "alpha\ttampered definition\n",  # fails forward round-trip
        "alpha\tone\r\n",  # CR
        "\n",
    ]
    for i, text in enumerate(bad_gnu_ansi):
        p = tmp / f"bad_gnu_ansi_{i}.txt"
        p.write_bytes(text.encode("utf-8"))
        assert (
            run_py(
                "check_tabfile_ansi.py", p, gnu_html_path, "--source", "gnu"
            ).returncode
            != 0
        ), f"bad GNU ANSI #{i} passed"

    for i, text in enumerate(
        [
            "alpha\ttampered\x1b[2J\n",
            "alpha\t\x1b[2J\n",
            "alpha\twrong body\n",
            "only text without headword\n",
        ]
    ):
        p = tmp / f"bad_fd_ansi_{i}.txt"
        p.write_bytes(text.encode("utf-8"))
        assert (
            run_py(
                "check_tabfile_ansi.py", p, fd_html_path, "--source", "firedict"
            ).returncode
            != 0
        ), f"bad FireDict ANSI #{i} passed"

    # Cross-pipeline converters must not pass for each other's ANSI format.
    assert (
        run_py(
            "check_tabfile_ansi.py", fd_ansi_path, fd_html_path, "--source", "gnu"
        ).returncode
        != 0
    )


def check_description_patch(tmp: Path) -> None:
    for version, md, extra in (
        ("0.54", ROOT / "data" / "description.md", []),
        (
            "w108121",
            ROOT / "data" / "description-firedict.md",
            [str(ROOT / "data" / "description-firedict.md")],
        ),
    ):
        for has_existing in (True, False):
            ifo = tmp / f"test_{version}_{has_existing}.ifo"
            base = "StarDict's dict ifo file\nbookname=GCIDE\n"
            if has_existing:
                base += "description=old value\n"
            ifo.write_bytes(
                (base + "idxfilesize=123\n").encode("utf-8").replace(b"\n", b"\r\n")
            )
            r = run_py("gen_patch.py", ifo, version, *extra)
            assert r.returncode == 0, r.stderr
            data = ifo.read_bytes()
            assert b"\r" not in data
            lines = data.decode("utf-8").split("\n")
            desc_lines = [line for line in lines if line.startswith("description=")]
            assert len(desc_lines) == 1
            body = " ".join(md.read_text(encoding="utf-8").split())
            assert desc_lines[0] == f"description=GCIDE {version} | {body}"
            assert lines[0] == "StarDict's dict ifo file" and "idxfilesize=123" in lines

    empty_md = tmp / "empty.md"
    empty_md.write_text("  \n", encoding="utf-8")
    assert run_py("gen_patch.py", tmp / "missing.ifo", "0.54").returncode != 0
    ok_ifo = tmp / "ok.ifo"
    ok_ifo.write_text("bookname=GCIDE\n", encoding="utf-8")
    assert run_py("gen_patch.py", ok_ifo, "0.54", empty_md).returncode != 0
    assert run_py("gen_patch.py", ok_ifo, "bad\nversion").returncode != 0


def check_script_cli_negatives() -> None:
    legacy = [
        "scripts/build.py",
        "scripts/check.py",
        "scripts/text_format.py",
        "scripts/html_to_ansi.py",
        "cache/firedict_text_format.py",
        "cache/firedict_html2ansi.py",
        "scripts/patch_stardict_description.py",
        ".github/workflows/firedict_release.yml",
    ]
    for rel in legacy:
        assert not (ROOT / rel).exists(), f"legacy file still present: {rel}"

    sync_cases = [
        [],
        ["--version", "0.54"],
        ["--version"],
        ["--source"],
        ["--source", "bogus"],
        ["--source", "gnu", "--source", "gnu"],
        ["--source", "firedict", "extra"],
        ["gnu"],
        ["--auto-version"],
    ]
    gen_cases = [
        [],
        ["--source", "bogus"],
        ["--source", "gnu", "--source", "firedict"],
        ["--source", "gnu", "--version", "0.54"],
        ["--source", "gnu", "--auto-version"],
        ["--source", "gnu", "--bookname", "X"],
        ["--source", "gnu", "--prefix", "x"],
        ["--source", "gnu", "--description", "x"],
        ["--source", "gnu", "--format", "all"],
        ["--source", "gnu", "--format", "stardict;sdcv"],
        ["--source", "gnu", "--format"],
        ["--source", "gnu", "--data", "--dist"],
        ["--source", "gnu", "--dist", "--data"],
        ["--source", "gnu", "--dist", "stardict"],
        ["extra", "--source", "gnu"],
    ]
    if os.environ.get("OS") == "Windows_NT" or sys.platform == "win32":
        gen_cases.append(["--source", "gnu", "--dist", "--format", "aard2"])
        gen_cases.append(["--source", "firedict", "--format", "aard2"])

    with tempfile.TemporaryDirectory(prefix="gcide-cli-check-") as td:
        fake_bin = Path(td) / "bin"
        fake_bin.mkdir()
        marker = Path(td) / "network_called.marker"
        fake_curl = fake_bin / "curl"
        fake_curl.write_text(
            f'#!/usr/bin/env bash\ntouch "{marker.as_posix()}"\nexit 99\n',
            encoding="utf-8",
        )
        env = dict(os.environ)
        env["PATH"] = f"{fake_bin}{os.pathsep}{env['PATH']}"

        for script, cases in (("sync.sh", sync_cases), ("gen.sh", gen_cases)):
            for args in cases:
                r = subprocess.run(
                    [BASH, str(SCRIPTS / script), *args],
                    cwd=ROOT,
                    env=env,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                assert r.returncode != 0, f"{script} {args} unexpectedly succeeded"
                assert not marker.exists(), (
                    f"{script} {args} reached network before validation"
                )

    assert (
        subprocess.run(
            [BASH, str(SCRIPTS / "sync.sh"), "--help"],
            check=False,
            capture_output=True,
        ).returncode
        == 0
    )
    assert (
        subprocess.run(
            [BASH, str(SCRIPTS / "gen.sh"), "--help"],
            check=False,
            capture_output=True,
        ).returncode
        == 0
    )


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="gcide-content-check-") as td:
        tmp = Path(td)
        check_gnu_text_rules()
        check_gnu_ansi_rules()
        check_firedict_text_rules()
        check_tabfile_contracts(tmp)
        check_description_patch(tmp)
    check_script_cli_negatives()
    print(
        "OK: GCIDE GNU and FireDict content, checker, description and CLI checks passed"
    )


if __name__ == "__main__":
    main()
