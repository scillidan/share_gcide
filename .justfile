_default:
    @just --list

[doc('install the venv dependencies (`just gen`/`check` use .venv)')]
setup:
    uv venv --allow-existing .venv
    uv pip install --python .venv -r requirements.txt

[doc('just gen <source> --version <version> --name <name> --prefix <prefix> [options]')]
gen *args:
    uv run python scripts/build.py {{args}}

[doc('check the shared local/Action build entry points')]
check:
    uv run python scripts/check.py
