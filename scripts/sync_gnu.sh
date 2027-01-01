#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
DOWNLOAD="$ROOT/download/gnu"
mkdir -p "$DOWNLOAD"
cd "$ROOT"

PY=python3
command -v "$PY" >/dev/null 2>&1 || PY=python

if (($#)); then
	echo "unknown argument for GNU sync: $1 (sync detects the latest upstream version)" >&2
	exit 2
fi

listing_tmp="$DOWNLOAD/.gcide-index.$$.html"
archive_tmp="$DOWNLOAD/.gcide.zip.$$.tmp"
extract_tmp="$DOWNLOAD/.extract.$$.tmp"
api_tmp="$DOWNLOAD/.release.$$.json"
version_tmp="$DOWNLOAD/.version.$$.tmp"
release_tmp="$DOWNLOAD/.new-release.$$.tmp"
trap 'rm -f "$listing_tmp" "$archive_tmp" "$api_tmp" "$version_tmp" "$release_tmp"; rm -rf "$extract_tmp"' EXIT

curl -fsSL --retry 3 "https://ftp.gnu.org/gnu/gcide/" -o "$listing_tmp"
version=$(grep -oE 'gcide-[0-9]+(\.[0-9]+)+\.zip' "$listing_tmp" | sed -E 's/^gcide-//; s/\.zip$//' | sort -u -V | tail -n 1 || true)
[[ "$version" =~ ^[0-9]+(\.[0-9]+)*$ ]] || {
	echo "failed to detect a valid GNU GCIDE version from upstream listing" >&2
	exit 1
}

source_dir="$DOWNLOAD/gcide-$version"
valid_source() {
	local dir=$1 letter
	[[ -d "$dir" ]] || return 1
	for letter in {A..Z}; do
		[[ -s "$dir/CIDE.$letter" ]] || return 1
	done
}

if valid_source "$source_dir"; then
	echo "already downloaded and verified: ${source_dir#"$ROOT/"}" >&2
else
	rm -rf "$source_dir"
	mkdir -p "$extract_tmp"
	archive="$DOWNLOAD/gcide-$version.zip"
	if [[ -s "$archive" ]] && unzip -q "$archive" -d "$extract_tmp" 2>/dev/null && valid_source "$extract_tmp/gcide-$version"; then
		echo "re-extracting from cached archive: download/gnu/$(basename "$archive")" >&2
	else
		rm -rf "$extract_tmp"
		mkdir -p "$extract_tmp"
		curl -fL --retry 3 "https://ftp.gnu.org/gnu/gcide/gcide-$version.zip" -o "$archive_tmp"
		unzip -q "$archive_tmp" -d "$extract_tmp"
		valid_source "$extract_tmp/gcide-$version" || {
			echo "downloaded gcide-$version.zip does not contain all 26 CIDE.[A-Z] files" >&2
			exit 1
		}
		mv -f "$archive_tmp" "$archive"
	fi
	# Windows AV/indexer locks can transiently block directory rename; retry briefly.
	moved=false
	for _ in 1 2 3 4 5 6 7 8 9 10; do
		if mv "$extract_tmp/gcide-$version" "$source_dir" 2>/dev/null; then
			moved=true
			break
		fi
		sleep 1
	done
	if [[ "$moved" != true ]] || ! valid_source "$source_dir"; then
		rm -rf "$source_dir"
		echo "failed to install verified source directory atomically" >&2
		exit 1
	fi
fi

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
