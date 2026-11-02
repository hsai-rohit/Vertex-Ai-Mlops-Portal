"""Trains the sample LightGBM iris model and saves model.txt next to this script.

Needs lightgbm==4.6.0, numpy==1.26.4 and scikit-learn==1.5.2
(scikit-learn only for the iris data; it is not needed for serving).
"""

from pathlib import Path

import lightgbm
from sklearn.datasets import load_iris

PARAMS = {
    "objective": "multiclass",
    "num_class": 3,
    # Fixed seed and one thread so every run gives the same model.
    "seed": 42,
    "deterministic": True,
    "num_threads": 1,
    "verbose": -1,
}


def main():
    features, labels = load_iris(return_X_y=True)
    model = lightgbm.train(PARAMS, lightgbm.Dataset(features, label=labels), num_boost_round=20)
    output = Path(__file__).parent / "model.txt"
    model.save_model(str(output))
    print(f"Saved {output} ({output.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
