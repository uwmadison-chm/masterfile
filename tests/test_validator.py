#!/usr/bin/env python

# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.


from masterfile import errors, validator
from masterfile.masterfile import Masterfile


def instance_filter(iterable, klass):
    return [i for i in iterable if isinstance(i, klass)]


class TestValidator:
    def test_good_path_has_no_errors(self, good_mf):
        ers = validator.run_all_validators(good_mf)
        assert len(ers) == 0

    def test_unreadable_extra_file_has_file_error(self, good_path):
        mf = Masterfile.load(good_path, extra_files=["nope.csv"])
        ers = validator.run_all_validators(mf)
        assert instance_filter(ers, errors.FileError)

    def test_problems_path_has_index_error(self, problems_mf):
        ers = validator.run_all_validators(problems_mf)
        assert instance_filter(ers, errors.IndexNotFoundError)

    def test_probelms_path_has_duplicate_index_error(self, problems_mf):
        assert instance_filter(
            validator.run_all_validators(problems_mf), errors.DuplicateIndexValueError
        )

    def test_probelms_path_has_missing_index_value_error(self, problems_mf):
        assert instance_filter(
            validator.run_all_validators(problems_mf), errors.MissingIndexValueError
        )

    def test_problems_path_has_duplicate_error(self, problems_mf):
        ers = validator.run_all_validators(problems_mf)
        assert instance_filter(ers, errors.DuplicateColumnError)

    def test_problems_path_has_column_format_error(self, problems_mf):
        ers = validator.run_all_validators(problems_mf)
        assert instance_filter(ers, errors.ColumnFormatError)

    def test_problems_path_has_component_not_in_dictionary_error(self, problems_mf):
        ers = validator.run_all_validators(problems_mf)
        assert instance_filter(ers, errors.ComponentNotInDictionaryError)

    def test_problems_path_has_dictionary_index_error(self, problems_mf):
        ers = validator.run_all_validators(problems_mf)
        assert instance_filter(ers, errors.DictionaryIndexNotFoundError)
