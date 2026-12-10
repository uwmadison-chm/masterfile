set shell := ["bash", "-cu"]

# List recipes
default:
    @just --list

# Install the package and dev dependencies into .venv
sync:
    uv sync

# Run the test suite; extra args go to pytest
test *args:
    uv run pytest {{ args }}

# Regenerate golden files after an intentional output change
update-golden:
    MASTERFILE_UPDATE_GOLDEN=1 uv run pytest tests/test_cli_golden.py

# Check lint and formatting
lint:
    uv run ruff check .
    uv run ruff format --check .

# Fix lint and formatting
fmt:
    uv run ruff check --fix .
    uv run ruff format .

# Type check
typecheck:
    uv run ty check

# Everything CI runs
check: lint typecheck test

# Time join on a large synthetic masterfile
bench dir="/tmp/mf-bench":
    uv run python scripts/make_bench_fixture.py {{ dir }}
    time uv run masterfile join {{ dir }} {{ dir }}.joined.csv

# Build sdist and wheel into dist/
build:
    uv build
