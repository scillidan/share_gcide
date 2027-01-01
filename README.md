# share_gcide

[![Release](https://github.com/scillidan/share_gcide/actions/workflows/release.yml/badge.svg)](https://github.com/scillidan/share_gcide/actions/workflows/release.yml)

Two separate dictionaries built from two separate pipelines: `gcide-<version>` (e.g. `gcide-0.54`) from [GNU GCIDE](https://gcide.gnu.org.ua/download) source zip, and `gcide-w<wordcount>` (e.g. `gcide-w108121`) from the FireDict StarDict `gcide.zip` on [Free StarDict dictionaries](https://tuxor1337.frama.io/firedict/dictionaries.html).

## Usage

1. Download files from [Releases](https://github.com/scillidan/share_gcide/releases).
2. Use them in GoldenDict (StarDict), sdcv or dictd.
3. See preview screenshot [here](asset/).

## Local build

Dependencies: `uv`, `just`, Bash, `curl`, `zip`, `unzip` and `sha256sum` (coreutils; macOS untested), with Python build tools installed from `requirements.txt`.

```sh
# Trust and install the mise-pinned check tools (hk, ruff, shfmt).
mise trust
mise install

# Run static checks and GNU/FireDict content checks.
just check

# Sync and build GNU GCIDE (or FireDict with --source firedict) in all supported formats.
just gen --source gnu
just gen --source firedict

# Sync only and generate only the HTML Tabfile (no ANSI Tabfile or packages).
just sync --source gnu
just gen --source gnu --data
just gen --source firedict --data

# Build from the last sync cache (download/<source>/.version and data/); syncs only if .version is missing.
just gen --source gnu --dist
just gen --source firedict --dist

# Select formats; --format is repeatable (aard2 requires Linux).
just gen --source gnu --dist --format stardict --format sdcv

# Re-generate and check the cached GNU HTML Tabfile from cached raw.
V=$(cat download/gnu/.version); uv run scripts/gen_tabfile.py "download/gnu/gcide-$V.raw.txt" "data/gcide-$V.txt" && uv run scripts/check_tabfile.py "data/gcide-$V.txt"
# Re-generate cached FireDict ANSI Tabfile and check it against cached HTML.
V=$(cat download/firedict/.version); uv run scripts/firedict_gen_tabfile_ansi.py "data/gcide-$V.txt" "data/gcide-$V-ansi.txt" && uv run scripts/check_tabfile_ansi.py "data/gcide-$V-ansi.txt" "data/gcide-$V.txt" --source firedict
```
