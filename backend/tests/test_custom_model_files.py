"""Tests for backend/custom_model_files.py. Expected values worked out by hand and agreed beforehand; nothing is imported, run or unpickled."""

import pytest

import custom_model_files

GOOD_PREDICTOR = b'''"""Predictor for a LightGBM iris model."""
import os

import lightgbm
import numpy


def load(artifacts_dir):
    return lightgbm.Booster(model_file=os.path.join(artifacts_dir, "model.txt"))


def predict(model, instances):
    return model.predict(numpy.array(instances)).argmax(axis=1).tolist()
'''

IMAGE = "asia-south1-docker.pkg.dev/my-project/mlops-repo/lgbm-iris"


def fake_pickle(module, name):
    # What pickle writes for "an object of class module.name" (protocol 2, GLOBAL opcode), kept tiny
    return b"\x80\x02c" + f"{module}\n{name}\n".encode() + b")\x81}b."


def test_good_predictor():
    assert custom_model_files.check_predictor(GOOD_PREDICTOR) == {
        "size_bytes": len(GOOD_PREDICTOR),
        "functions": ["load", "predict"],
        "imports": ["lightgbm", "numpy", "os"],
    }


def test_predictor_syntax_error():
    with pytest.raises(ValueError, match="predictor.py has a syntax error on line 1"):
        custom_model_files.check_predictor(b"def load(:\n")


def test_predictor_needs_load_and_predict():
    with pytest.raises(ValueError, match=r"must define load\(artifacts_dir\)"):
        custom_model_files.check_predictor(b"def predict(model, instances):\n    return []\n")
    one_arg = b"def load(d):\n    return 1\n\ndef predict(instances):\n    return []\n"
    with pytest.raises(ValueError, match=r"must define predict\(model, instances\)"):
        custom_model_files.check_predictor(one_arg)
    async_predict = b"def load(d):\n    return 1\n\nasync def predict(model, instances):\n    return []\n"
    with pytest.raises(ValueError, match=r"must define predict\(model, instances\)"):
        custom_model_files.check_predictor(async_predict)
    in_class = b"class P:\n    def load(self, d):\n        pass\n\n    def predict(self, m, i):\n        pass\n"
    with pytest.raises(ValueError, match="must define load"):
        custom_model_files.check_predictor(in_class)


def test_predictor_bad_bytes():
    with pytest.raises(ValueError, match="predictor.py is empty"):
        custom_model_files.check_predictor(b"")
    with pytest.raises(ValueError, match="must be UTF-8 text"):
        custom_model_files.check_predictor(b"\xff\xfe")
    with pytest.raises(ValueError, match="predictor.py could not be read as Python"):
        custom_model_files.check_predictor(b"x = 1\x00")
    with pytest.raises(ValueError, match="larger than 1 MB"):
        custom_model_files.check_predictor(b"#" * (1024 * 1024 + 1))


def test_parse_requirements():
    data = b"# c\nlightgbm==4.6.0  # model\n\nNumPy==1.26.4\npandas[performance]==2.2.3\nLight_GBM==1.0\n"
    requirements = custom_model_files.parse_requirements(data)
    assert requirements == [("lightgbm", "4.6.0"), ("numpy", "1.26.4"), ("pandas", "2.2.3"), ("light-gbm", "1.0")]
    assert custom_model_files.requirement_texts(requirements[:2]) == ["lightgbm==4.6.0", "numpy==1.26.4"]


def test_bad_requirements():
    for data in (b"lightgbm", b"lightgbm>=4.0"):
        with pytest.raises(ValueError, match="line 1: write it as package==version"):
            custom_model_files.parse_requirements(data)
    for data in (b"-r x.txt", b"--index-url https://x"):
        with pytest.raises(ValueError, match="options like -r, -e and --index-url are not allowed"):
            custom_model_files.parse_requirements(data)
    for data in (b"git+https://github.com/a/b", b"pkg @ https://x/y.whl"):
        with pytest.raises(ValueError, match="URLs and file paths are not allowed"):
            custom_model_files.parse_requirements(data)
    with pytest.raises(ValueError, match="lists numpy twice"):
        custom_model_files.parse_requirements(b"numpy==1\nnumpy==2")
    with pytest.raises(ValueError, match="lists no packages"):
        custom_model_files.parse_requirements(b"# only\n\n")


def test_framework_pin():
    custom_model_files.check_framework_pin("LightGBM", "4.6.0", [("lightgbm", "4.6.0")])
    with pytest.raises(ValueError, match="must pin lightgbm==4.6.0"):
        custom_model_files.check_framework_pin("LightGBM", "4.6.0", [("numpy", "1.26.4")])
    with pytest.raises(ValueError, match="pins lightgbm==4.6.0 but Framework Version is 4.5.0"):
        custom_model_files.check_framework_pin("LightGBM", "4.5.0", [("lightgbm", "4.6.0")])
    with pytest.raises(ValueError, match="must pin torch==2.4.1"):
        custom_model_files.check_framework_pin("PyTorch", "2.4.1", [])
    custom_model_files.check_framework_pin("Custom", "1.0", [])


def test_image_uri():
    assert custom_model_files.check_image_uri(IMAGE + ":v1") == IMAGE + ":v1"
    digest = IMAGE + "@sha256:" + "a" * 64
    assert custom_model_files.check_image_uri(digest) == digest
    for uri in ("gcr.io/p/i:1", "docker.io/library/python:3.11"):
        with pytest.raises(ValueError, match="must be an Artifact Registry image"):
            custom_model_files.check_image_uri(uri)
    with pytest.raises(ValueError, match="needs a tag"):
        custom_model_files.check_image_uri(IMAGE)
    with pytest.raises(ValueError, match="must be an Artifact Registry image"):
        custom_model_files.check_image_uri("asia-south1-docker.pkg.dev/My-Project/mlops-repo/lgbm:v1")


def test_other_artifact():
    assert custom_model_files.check_artifact("model.txt", b"0123456789") == {"file_type": "other", "size_bytes": 10}
    with pytest.raises(ValueError, match="Artifact file name"):
        custom_model_files.check_artifact("../x", b"0123456789")
    with pytest.raises(ValueError, match="The file is empty"):
        custom_model_files.check_artifact("model.txt", b"")


def test_pickle_artifact():
    with pytest.raises(ValueError, match="unsafe code: os.system"):
        custom_model_files.check_artifact("m.pkl", fake_pickle("os", "system"))
    data = fake_pickle("sklearn.linear_model._logistic", "LogisticRegression")
    assert custom_model_files.check_artifact("m.pkl", data)["modules"] == ["sklearn"]
