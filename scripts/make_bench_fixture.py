"""
Write a large synthetic masterfile for benchmarking `masterfile join`.

    uv run python scripts/make_bench_fixture.py /tmp/mf-bench
"""

import csv
import random
import sys
from pathlib import Path

FILES = 40
COLUMNS_PER_FILE = 100
PARTICIPANTS = 3000
PER_FILE = 2500


def main(out_dir: str) -> None:
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    rng = random.Random(0)
    (root / "settings.yml").write_text(
        "index_column: ppt_id\ncomponents: [modality, timepoint, measure, variable]\n"
    )
    ppts = [f"{i:04d}" for i in range(PARTICIPANTS)]
    for f in range(FILES):
        cols = [f"sr_t{f % 4}_m{f}_v{j}" for j in range(COLUMNS_PER_FILE)]
        with open(root / f"f{f}.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["ppt_id", *cols])
            for p in rng.sample(ppts, PER_FILE):
                w.writerow([p, *(str(rng.random()) for _ in cols)])


if __name__ == "__main__":
    main(sys.argv[1])
