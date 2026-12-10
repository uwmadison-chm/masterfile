#!/usr/bin/env python

# Part of the masterfile package: https://github.com/uwmadison-chm/masterfile
# Copyright (c) 2020 Board of Regents of the University of Wisconsin System
# Written by Nate Vack <njvack@wisc.edu> at the Center for Healthy Minds
# at the University of Wisconsin-Madison.
# Released under MIT licence; see LICENSE at the package root.

from glob import glob
from os import path

import pytest

from masterfile.masterfile import Masterfile


@pytest.fixture()
def example_path():
    return path.join(path.dirname(path.abspath(__file__)), "examples")


@pytest.fixture()
def good_path(example_path):
    return path.join(example_path, "good")


@pytest.fixture()
def good_csvs(good_path):
    return glob(path.join(good_path, "*csv"))


@pytest.fixture()
def problems_path(example_path):
    return path.join(example_path, "problems")


@pytest.fixture()
def good_mf(good_path):
    return Masterfile.load(good_path)


@pytest.fixture()
def good_dict(good_mf):
    return good_mf.dictionary


@pytest.fixture()
def problems_mf(problems_path):
    return Masterfile.load(problems_path)
