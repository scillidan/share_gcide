#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"

bookname=GCIDE
source_name=
mode=all
formats=()
pyglossary_cmd=()

usage() {
	cat <<'EOF'
Usage: just gen --source gnu|firedict [--data | --dist] [--format FORMAT]...
Formats: stardict, sdcv, dictd, yomichan, aard2 (default: all supported on this platform).
--format may be repeated; aard2 is not supported on Windows.
EOF
}

pyglossary() {
	if ((${#pyglossary_cmd[@]} == 0)); then
		if [[ "${OS:-}" == Windows_NT ]]; then
			# PyGlossary cannot locate package data in uv's ephemeral Windows environments.
			uv venv --allow-existing "$ROOT/.venv" >&2
			uv pip install --python "$ROOT/.venv" -r "$ROOT/requirements.txt" >&2
			pyglossary_cmd=("$ROOT/.venv/Scripts/pyglossary.exe" --ui=cmd)
		else
			pyglossary_cmd=(uv run --no-project --with-requirements "$ROOT/requirements.txt" pyglossary --ui=cmd)
		fi
	fi
	"${pyglossary_cmd[@]}" "$@"
}

zip_stardict() {
	local stem=$1 zip_name=$2
	local files=("$stem.ifo" "$stem.idx")
	local file
	for file in "${files[@]}"; do
		[[ -f "$file" ]] || {
			echo "packaging stardict: missing $file" >&2
			return 1
		}
	done
	if [[ -f "$stem.dict.dz" ]]; then
		files+=("$stem.dict.dz")
	elif [[ -f "$stem.dict" ]]; then
		files+=("$stem.dict")
	else
		echo "packaging stardict: missing $stem.dict or $stem.dict.dz" >&2
		return 1
	fi
	[[ ! -f "$stem.syn" ]] || files+=("$stem.syn")
	rm -f "$zip_name"
	zip -q -j "$zip_name" "${files[@]}"
}

zip_dictd() {
	local stem=$1 zip_name=$2
	[[ -f "$stem.index" ]] || {
		echo "packaging dictd: missing $stem.index" >&2
		return 1
	}
	[[ -f "$stem.dict.dz" ]] || {
		echo "packaging dictd: missing $stem.dict.dz" >&2
		return 1
	}
	rm -f "$zip_name"
	zip -q -j "$zip_name" "$stem.index" "$stem.dict.dz"
}

main() {
	mode=all
	formats=()
	source_name=

	while (($#)); do
		case "$1" in
		--source)
			(($# >= 2)) || {
				echo "--source requires a value (gnu or firedict)" >&2
				exit 2
			}
			[[ -z "$source_name" ]] || {
				echo "duplicate --source" >&2
				exit 2
			}
			source_name=$2
			shift 2
			;;
		--data)
			[[ "$mode" == all ]] || {
				echo "choose only one of --data/--dist" >&2
				exit 2
			}
			mode=data
			shift
			;;
		--dist)
			[[ "$mode" == all ]] || {
				echo "choose only one of --data/--dist" >&2
				exit 2
			}
			mode=dist
			shift
			;;
		--format)
			(($# >= 2)) || {
				echo "--format requires a value" >&2
				exit 2
			}
			case "$2" in
			stardict | sdcv | dictd | yomichan | aard2) formats+=("$2") ;;
			*)
				echo "unsupported format: $2 (expected stardict, sdcv, dictd, yomichan or aard2)" >&2
				exit 2
				;;
			esac
			shift 2
			;;
		-h | --help)
			usage
			exit 0
			;;
		*)
			echo "unknown argument: $1" >&2
			usage >&2
			exit 2
			;;
		esac
	done

	case "$source_name" in
	gnu | firedict) ;;
	*)
		echo "missing or invalid --source: ${source_name:-<none>} (expected gnu or firedict)" >&2
		exit 2
		;;
	esac

	is_windows=false
	[[ "${OS:-}" == Windows_NT ]] && is_windows=true

	has_format() {
		local requested=$1 f
		for f in "${formats[@]}"; do
			[[ "$f" == "$requested" ]] && return 0
		done
		return 1
	}

	if ((${#formats[@]} == 0)); then
		formats=(stardict sdcv dictd yomichan)
		[[ "$is_windows" == true ]] || formats+=(aard2)
	fi
	if [[ "$is_windows" == true ]] && has_format aard2; then
		echo "aard2 is not supported on Windows (requires PyICU); omit --format aard2" >&2
		exit 2
	fi

	cache_dir="download/$source_name"
	if [[ "$mode" != dist ]]; then
		bash scripts/sync.sh --source "$source_name" >&2
	elif [[ ! -s "$cache_dir/.version" ]]; then
		bash scripts/sync.sh --source "$source_name" >&2
	fi
	version=$(tr -d '\r' <"$cache_dir/.version")
	case "$source_name" in
	gnu) [[ "$version" =~ ^[0-9]+(\.[0-9]+)*$ ]] ;;
	firedict) [[ "$version" =~ ^w[0-9]+$ ]] ;;
	esac || {
		echo "invalid cached $source_name version: ${version:-<empty>}" >&2
		exit 1
	}

	prefix="gcide-$version"
	html="data/$prefix.txt"
	ansi="data/$prefix-ansi.txt"
	mkdir -p data dist

	if [[ "$mode" != dist ]]; then
		if [[ "$source_name" == gnu ]]; then
			raw="$cache_dir/gcide-$version.raw.txt"
			uv run scripts/cide2tabfile.py "download/gnu/gcide-$version" "$raw"
			uv run scripts/gen_tabfile.py "$raw" "$html"
			# Keep generated tag report with the download cache, not data/.
			mv -f "data/$(basename "$prefix")_check_tags.log" "download/gnu/${prefix}_check_tags.log"
		else
			raw="$cache_dir/gcide-$version.raw.txt"
			pyglossary "download/firedict/gcide/stardict.ifo" "$raw" \
				--read-format=Stardict --write-format=Tabfile --name="$bookname"
			uv run scripts/firedict_gen_tabfile.py "$raw" "$html"
		fi
	fi

	[[ -s "$html" ]] || {
		echo "missing $html; run just gen --source $source_name --data first" >&2
		exit 1
	}
	uv run scripts/check_tabfile.py "$html"

	if [[ "$mode" == data ]]; then
		exit 0
	fi

	if has_format sdcv || has_format dictd; then
		if [[ "$source_name" == gnu ]]; then
			uv run scripts/gen_tabfile_ansi.py "$html" "$ansi"
		else
			uv run scripts/firedict_gen_tabfile_ansi.py "$html" "$ansi"
		fi
		uv run scripts/check_tabfile_ansi.py "$ansi" "$html" --source "$source_name"
	fi

	description_md="data/description.md"
	[[ "$source_name" == gnu ]] || description_md="data/description-firedict.md"

	tmp=$(mktemp -d "$ROOT/dist/.build.XXXXXX")
	trap 'rm -rf "$tmp"' EXIT
	artifacts=()
	if has_format stardict; then
		stem="$tmp/${prefix}-stardict"
		pyglossary "$html" "$stem" --read-format=Tabfile --write-format=Stardict --name="$bookname"
		uv run scripts/gen_patch.py "$stem.ifo" "$version" "$description_md"
		zip_stardict "$stem" "dist/$prefix-stardict.zip"
		artifacts+=("dist/$prefix-stardict.zip")
	fi
	if has_format sdcv; then
		stem="$tmp/${prefix}-sdcv"
		pyglossary "$ansi" "$stem" --read-format=Tabfile --write-format=Stardict --name="$bookname"
		uv run scripts/gen_patch.py "$stem.ifo" "$version" "$description_md"
		zip_stardict "$stem" "dist/$prefix-sdcv.zip"
		artifacts+=("dist/$prefix-sdcv.zip")
	fi
	if has_format dictd; then
		stem="$tmp/${prefix}-dictd"
		pyglossary "$ansi" "$stem" --read-format=Tabfile --write-format=DictOrg --write-options=dictzip=true --name="$bookname"
		zip_dictd "$stem" "dist/$prefix-dictd.zip"
		artifacts+=("dist/$prefix-dictd.zip")
	fi
	if has_format yomichan; then
		pyglossary "$html" "dist/$prefix-yomichan.zip" --read-format=Tabfile --write-format=Yomichan --name="$bookname"
		[[ -s "dist/$prefix-yomichan.zip" ]] || {
			echo "missing output: dist/$prefix-yomichan.zip" >&2
			exit 1
		}
		artifacts+=("dist/$prefix-yomichan.zip")
	fi
	if has_format aard2; then
		pyglossary "$html" "dist/$prefix-aard2.slob" --read-format=Tabfile --write-format=Aard2Slob --name="$bookname"
		[[ -s "dist/$prefix-aard2.slob" ]] || {
			echo "missing output: dist/$prefix-aard2.slob" >&2
			exit 1
		}
		artifacts+=("dist/$prefix-aard2.slob")
	fi

	(
		cd dist
		names=()
		for file in "${artifacts[@]}"; do
			names+=("$(basename "$file")")
		done
		sha256sum "${names[@]}" >SHA256SUMS.tmp
		mv -f SHA256SUMS.tmp SHA256SUMS
	)
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
	main "$@"
fi
