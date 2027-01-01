set positional-arguments

_default:
    @just --list

[doc('sync latest upstream GNU or FireDict source (--source gnu|firedict)')]
sync *args:
    @bash scripts/sync.sh "$@"

[doc('build GNU or FireDict data and/or formats (--source gnu|firedict)')]
gen *args:
    @bash scripts/gen.sh "$@"

[doc('run static checks and GCIDE content checks')]
check:
    @mise exec -- hk check --all
    @uv run scripts/check_gcide.py
