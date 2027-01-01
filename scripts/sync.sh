#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
source_name=

usage() {
	cat <<'EOF'
Usage: just sync --source gnu|firedict
Detect and cache the latest upstream source (no custom version override).
Writes download/<source>/.version and .new-release.
EOF
}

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
	-h | --help)
		usage
		exit 0
		;;
	*)
		echo "unknown argument for sync: $1 (expected --source gnu|firedict)" >&2
		exit 2
		;;
	esac
done

case "$source_name" in
gnu) exec bash "$ROOT/scripts/sync_gnu.sh" ;;
firedict) exec bash "$ROOT/scripts/sync_firedict.sh" ;;
*)
	echo "missing or invalid --source: ${source_name:-<none>} (expected gnu or firedict)" >&2
	exit 2
	;;
esac
