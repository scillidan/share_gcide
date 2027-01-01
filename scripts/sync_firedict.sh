#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
DOWNLOAD="$ROOT/download/firedict"
mkdir -p "$DOWNLOAD"
cd "$ROOT"

PY=python3
command -v "$PY" >/dev/null 2>&1 || PY=python

if (($#)); then
	echo "unknown argument for FireDict sync: $1 (sync derives w<wordcount> from upstream)" >&2
	exit 2
fi

url="https://tovotu.de/data/stardict/gcide.zip"
archive="$DOWNLOAD/gcide.zip"
source_dir="$DOWNLOAD/gcide"
archive_tmp="$DOWNLOAD/.gcide.zip.$$.tmp"
extract_tmp="$DOWNLOAD/.extract.$$.tmp"
api_tmp="$DOWNLOAD/.release.$$.json"
version_tmp="$DOWNLOAD/.version.$$.tmp"
release_tmp="$DOWNLOAD/.new-release.$$.tmp"
trap 'rm -f "$archive_tmp" "$api_tmp" "$version_tmp" "$release_tmp"; rm -rf "$extract_tmp"' EXIT

source_wordcount() {
	local ifo=$1 wordcount
	[[ -s "$ifo" ]] || return 1
	wordcount=$(sed -n 's/^wordcount=\([0-9][0-9]*\)\r\?$/\1/p' "$ifo" | head -n 1)
	[[ "$wordcount" =~ ^[0-9]+$ ]] || return 1
	printf '%s' "$wordcount"
}

valid_source() {
	local dir=$1
	[[ -s "$dir/gcide/stardict.idx" ]] || return 1
	if [[ ! -s "$dir/gcide/stardict.dict.dz" && ! -s "$dir/gcide/stardict.dict" ]]; then
		return 1
	fi
	source_wordcount "$dir/gcide/stardict.ifo" >/dev/null
}

if valid_source "$DOWNLOAD"; then
	echo "already downloaded and verified: ${source_dir#"$ROOT/"}" >&2
else
	rm -rf "$source_dir"
	mkdir -p "$extract_tmp"
	if [[ -s "$archive" ]] && unzip -q "$archive" -d "$extract_tmp" 2>/dev/null && valid_source "$extract_tmp"; then
		echo "re-extracting from cached archive: download/firedict/gcide.zip" >&2
	else
		rm -rf "$extract_tmp"
		mkdir -p "$extract_tmp"
		curl -fL --retry 3 "$url" -o "$archive_tmp"
		unzip -q "$archive_tmp" -d "$extract_tmp"
		valid_source "$extract_tmp" || {
			echo "downloaded gcide.zip is missing valid stardict files or numeric wordcount" >&2
			exit 1
		}
		mv -f "$archive_tmp" "$archive"
	fi
	moved=false
	for _ in 1 2 3 4 5 6 7 8 9 10; do
		if mv "$extract_tmp/gcide" "$source_dir" 2>/dev/null; then
			moved=true
			break
		fi
		sleep 1
	done
	if [[ "$moved" != true ]] || ! valid_source "$DOWNLOAD"; then
		rm -rf "$source_dir"
		echo "failed to install verified source directory atomically" >&2
		exit 1
	fi
fi

wc=$(source_wordcount "$source_dir/stardict.ifo")
version="w$wc"
[[ "$version" =~ ^w[0-9]+$ ]] || {
	echo "invalid FireDict version derived from wordcount" >&2
	exit 1
}

repo=${GITHUB_REPOSITORY:-}
if [[ -z "$repo" ]]; then
	remote=$(git -C "$ROOT" remote get-url origin 2>/dev/null || true)
	repo=$(printf '%s\n' "$remote" | sed -E 's#.*github\.com[:/]##; s#\.git$##')
fi
[[ -n "$repo" ]] || {
	echo "cannot determine GitHub repository for Release query" >&2
	exit 1
}

api=(curl -sS -L --retry 3 -H 'Accept: application/vnd.github+json')
if [[ -n "${GH_TOKEN:-}" ]]; then
	api+=(-H "Authorization: Bearer $GH_TOKEN")
fi
if ! http_code=$("${api[@]}" -o "$api_tmp" -w '%{http_code}' "https://api.github.com/repos/$repo/releases/tags/$version"); then
	echo "GitHub Release query failed (network/timeout error)" >&2
	exit 1
fi

new_release=false
if [[ "$http_code" == "404" ]]; then
	new_release=true
	echo "No GitHub Release for $version yet (HTTP 404): build and release are allowed." >&2
elif [[ "$http_code" == "200" ]]; then
	"$PY" -c 'import json,sys
with open(sys.argv[1], encoding="utf-8") as f:
    data = json.load(f)
tag = data.get("tag_name") if isinstance(data, dict) else None
if tag != sys.argv[2]:
    sys.exit(1)' "$api_tmp" "$version" 2>/dev/null || {
		echo "invalid GitHub Release JSON for tag $version (HTTP 200)" >&2
		exit 1
	}
	echo "GitHub Release $version already exists: skipping build and release in CI." >&2
else
	echo "GitHub Release query failed with HTTP $http_code" >&2
	exit 1
fi

printf '%s\n' "$version" >"$version_tmp"
mv -f "$version_tmp" "$DOWNLOAD/.version"
printf '%s\n' "$new_release" >"$release_tmp"
mv -f "$release_tmp" "$DOWNLOAD/.new-release"
if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
	{
		printf 'version=%s\n' "$version"
		printf 'new_release=%s\n' "$new_release"
	} >>"$GITHUB_OUTPUT"
fi
printf '%s\n' "$version"
