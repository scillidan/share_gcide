# share_gcide

[![Release](https://github.com/scillidan/share_gcide/actions/workflows/release.yml/badge.svg)](https://github.com/scillidan/share_gcide/actions/workflows/release.yml) [![Release (data from FireDict)](https://github.com/scillidan/share_gcide/actions/workflows/firedict_release.yml/badge.svg)](https://github.com/scillidan/share_gcide/actions/workflows/firedict_release.yml)

The data of `gcide-$version` is from [GNU CIDE](https://gcide.gnu.org.ua/download).

The data of `gcide-w108121` is from `gcide.zip` (StarDict) on [Free StarDict dictionaries](https://tuxor1337.frama.io/firedict/dictionaries.html) ([0.48](https://dict.org/bin/Dict?Form=Dict3&Database=gcide)?). Only one obvious style repair was made.

## Usage

1. Download files from [Releases](https://github.com/scillidan/share_gcide/releases).
2. Use them in GoldenDict (StarDict).
3. See preview screenshot [here](asset/).

### Local build

Run `just setup`, then build from an upstream source or Tabfile with `just gen`. Output defaults to `dist/`; add `--format "stardict;sdcv"` for a smaller build. Run `just check` for the same lightweight gate used by Actions. GCIDE keeps its separate source converter:

```sh
uv run python scripts/cide2tabfile.py gcide-0.54 _gcide-0.54.txt
just gen _gcide-0.54.txt --version 0.54 --name GCIDE --prefix gcide-0.54
```
