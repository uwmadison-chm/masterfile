# masterfile

[![DOI](https://zenodo.org/badge/100069618.svg)](https://zenodo.org/badge/latestdoi/100069618)

## Tools to organize, document, and validate the variables of interest in scientific studies

## Installation

    uv tool install masterfile

## Command line usage

`masterfile --help` lists the subcommands, and `masterfile COMMAND --help` shows each one's options. Put `-v` before or after the command for debug output. `python -m masterfile` works too.

Like git, every command works on the masterfile containing the current directory: the nearest directory at or above it that has a settings file. To work on another one, use `-C DIR`, which runs as if you'd started in `DIR` (relative paths you pass are then resolved from `DIR`, as with `git -C`).

### Create

    masterfile create [out_file]

### Pretty

    masterfile pretty [--no-condense] [out_file]

### Join

    masterfile join [out_file]

`out_file` defaults to stdout for `create`, `pretty`, and `join`.

### Extract

    masterfile extract [-s|--skip ROWS] [--index-column COL]
                       [-o|--out-dir DIR] [--rename PATTERN REPLACEMENT ...]
                       csv_file [csv_file ...]

Extract writes each input into the masterfile directory (or `--out-dir DIR`) under the same file name. `--rename` applies a Python regular expression substitution (`re.sub`) to each output name without its `.csv`; repeat it to apply several in order. For example, from inside the masterfile, to turn `../scored/foo_scored.csv` into `foo.csv`:

    masterfile extract ../scored/*_scored.csv --rename '_scored$' ''

`-o -` writes a single input to stdout instead.

Every input and output name is checked before anything is written. If any file has a problem, two inputs would get the same output name, or an output would overwrite an input, nothing is written. Running one command for many files is much faster than running it once per file, since most of the time for a single file goes to starting Python.

### Validate

    masterfile validate [file [file ...]]


## Settings

Each masterfile directory needs exactly one settings file: `settings.yml` (or `settings.yaml`), `settings.toml`, or `settings.json`. If there's more than one, masterfile stops with an error. All formats take the same keys:

```yaml
index_column: ppt_id
components: [modality, timepoint, measure, variable]
orderings:            # optional: preferred order of values per component
  timepoint: [pre, post]
```

```toml
index_column = "ppt_id"
components = ["modality", "timepoint", "measure", "variable"]

[orderings]
timepoint = ["pre", "post"]
```

## Python usage

```python
import masterfile

# Reads the settings file, every .csv in /path, and the dictionary in
# /path/dictionary.
mf = masterfile.load("/path")

# All data files joined on the index column, as a polars DataFrame with the
# index column first and every value a string. Raises
# masterfile.errors.LoadError if there are unreadable files, duplicate IDs, or
# duplicate columns. Use df.to_pandas() if you need pandas.
df = mf.dataframe
```

## CSV file format

CSV files should be comma-separated (no surprise there) and have DOS line endings (CRLF). They should not have the stupid UTF-8 signature at the start. UTF-8 characters are fine. Missing data is indicated by an empty cell. Quoting should be like Excel does.

Basically, you want Excel-for-Windows-style CSV files with no UTF-8 signature.

## Dictionaries

* CSV format
* Has AT LEAST two columns: component, short_name
* Those are the indexes
* There shouldn't be any repeats in the index
* The settings file's `components` list says what should exist in the component column
* Things with blank component are ignored (TODO: Maybe?)


## Exclusion files (not implemented yet)

* CSV format
* Live in exclusions/
* One row per ppt, one column per value
* Has index column, same as data file
* Blanks mean "Use this value," nonblanks mean "exclude this value"
* Things in the cells may be codes; these codes may be defined in the settings file
* If data is excluded for more than one reason, separate codes with ","
* Not all rows / columns in masterfiles need to be included in exclusion files. Missing rows / columns are treated like blank values.


## Data checks

Here are some (all?) of the things to do to verify you have semantically reasonable data:

* Variable parts not in dictionaries
* Missing participant_id column
* Repeated paticipant_id column
* Blanks in participant_id column
* Duplicate columns
* Column names not matching format

## Getting started for development

Create a virtualenv:

    virtualenv ~/env/masterfile
    source ~/env/masterfile/bin/activate

Install the requirements and this module for development:

    pip install -r requirements_dev.txt
    pip install -e .

Run tests:

    pytest

Run tests across all supported Python versions:

    tox

To run in a specific python version:

    tox -e py37

## Credits

Written by Nate Vack <njvack@wisc.edu> with help from Dan Fitch <dfitch@wisc.edu>

masterfile packages some wonderful tools: [schema](https://github.com/halst/schema) and [attrs](https://github.com/python-attrs/attrs).

schema is copyright (c) 2012 Vladimir Keleshev, vladimir@keleshev.com

attrs is copyright (c) 2015 Hynek Schlawack

## Development

You need [uv](https://docs.astral.sh/uv/) and [just](https://just.systems/).

    just sync      # create .venv with dev dependencies
    just check     # lint, type check, and test (what CI runs)
    just fmt       # auto-fix lint and formatting

The tests in `tests/test_cli_golden.py` compare command output byte-for-byte with files in `tests/golden/`. If you change output on purpose, run `just update-golden` and commit the diff.
