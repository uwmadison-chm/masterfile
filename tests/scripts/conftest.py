import os

import pytest


@pytest.fixture(autouse=True)
def _restore_cwd():
    # `masterfile -C DIR` changes the process's directory; put it back.
    cwd = os.getcwd()
    yield
    os.chdir(cwd)
