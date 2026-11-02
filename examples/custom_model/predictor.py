"""Sample custom predictor for Module 4 Method 2 (LightGBM iris model).

The portal's prediction server calls load() once at start-up and predict() for every request.
This file only runs inside the model image; the portal checks it but never runs it.
"""

import os

import lightgbm
import numpy


def load(artifacts_dir):
    # model.txt is LightGBM's own text format, not a pickle
    return lightgbm.Booster(model_file=os.path.join(artifacts_dir, "model.txt"))


def predict(model, instances):
    # instances: [sepal length, sepal width, petal length, petal width] rows
    probabilities = model.predict(numpy.array(instances))
    # Class index: 0 setosa, 1 versicolor, 2 virginica
    return probabilities.argmax(axis=1).tolist()
