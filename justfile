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

# Everything CI runs (ty is advisory until #32 lands)
check: lint test
    -uv run ty check

# Build sdist and wheel into dist/
build:
    uv build
