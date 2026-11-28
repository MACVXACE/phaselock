"""Deterministic dev/test split of ds004148 subjects (SPEC §6.4). Uses participant IDs only."""
import json
from pathlib import Path

import numpy as np

SEED = 20261129
N_DEV = 20


def make_split(ids, seed=SEED, n_dev=N_DEV):
    ids = sorted(ids)
    perm = np.random.default_rng(seed).permutation(len(ids))
    dev = sorted(ids[i] for i in perm[:n_dev])
    test = sorted(ids[i] for i in perm[n_dev:])
    return {"seed": seed, "rng": "numpy.random.default_rng(seed).permutation(sorted(ids))",
            "n_dev": len(dev), "n_test": len(test), "dev": dev, "test": test}


def load_split(path):
    return json.loads(Path(path).read_text())


if __name__ == "__main__":
    import sys
    ids = [l.strip() for l in Path(sys.argv[1]).read_text().split() if l.strip()]
    Path(sys.argv[2]).write_text(json.dumps(make_split(ids), indent=1) + "\n")
