import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _restore_cwd():
    # `masterfile -C DIR` changes the process's directory; put it back.
    cwd = Path.cwd()
    yield
    os.chdir(cwd)
