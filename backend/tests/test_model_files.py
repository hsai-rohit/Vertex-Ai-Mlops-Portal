"""Tests for backend/model_files.py. Expected values worked out by hand and agreed beforehand; no Google Cloud calls, nothing is unpickled."""

import collections
import datetime
import io
import pickle

import pytest

import model_files

LOGISTIC = "sklearn.linear_model._logistic"


def fake_pickle(module, name):
    # What pickle writes for "an object of class module.name" (protocol 2, GLOBAL opcode), kept tiny
    return b"\x80\x02c" + f"{module}\n{name}\n".encode() + b")\x81}b."


def test_file_type_from_extension():
    assert model_files.file_type_of("model.pkl") == "pickle"
    assert model_files.file_type_of("MODEL.JOBLIB") == "joblib"
    with pytest.raises(ValueError, match="Only .pkl and .joblib"):
        model_files.file_type_of("model.h5")


def test_size_limits():
    with pytest.raises(ValueError, match="empty"):
        model_files.check_size(0)
    with pytest.raises(ValueError, match="larger than 100 MB"):
        model_files.check_size(100 * 1024 * 1024 + 1)
    model_files.check_size(999)


def test_pickle_header():
    with pytest.raises(ValueError, match="not a pickle"):
        model_files.check_pickle_header(b"feature,label\n1,2\n")
    with pytest.raises(ValueError, match="not a pickle"):
        model_files.check_pickle_header(b"x^abc")
    model_files.check_pickle_header(fake_pickle(LOGISTIC, "LogisticRegression"))


def test_names_from_global_opcode():
    data = fake_pickle(LOGISTIC, "LogisticRegression")
    assert model_files.imported_names(data) == ([f"{LOGISTIC}.LogisticRegression"], True)


def test_names_from_stack_global_opcode():
    data = pickle.dumps(collections.OrderedDict(a=1))
    assert model_files.imported_names(data) == (["collections.OrderedDict"], True)


def test_names_from_memoized_module_string():
    data = pickle.dumps([datetime.date(2026, 11, 1), datetime.time(9, 30), datetime.date(2026, 11, 2)])
    assert model_files.imported_names(data) == (["datetime.date", "datetime.time"], True)


def test_names_stop_at_raw_joblib_bytes():
    data = fake_pickle(LOGISTIC, "LogisticRegression")[:-1] + b"\x06\x07raw"
    assert model_files.imported_names(data) == ([f"{LOGISTIC}.LogisticRegression"], False)


def test_unsafe_imports():
    with pytest.raises(ValueError, match="unsafe code: os.system"):
        model_files.check_unsafe(["os.system"])
    with pytest.raises(ValueError, match="unsafe code: builtins.eval"):
        model_files.check_unsafe(["builtins.eval"])
    model_files.check_unsafe(["builtins.slice", "numpy.dtype"])
    # INST (protocol 0 opcode, still accepted in a protocol 2 file) imports like GLOBAL
    inst_pickle = b"\x80\x02(ios\nsystem\n."
    assert model_files.imported_names(inst_pickle) == (["os.system"], True)
    with pytest.raises(ValueError, match="unsafe code: os.system"):
        model_files.validate_model_file("evil.pkl", inst_pickle, "Scikit-Learn")


def test_framework_check():
    message = r"does not look like a Scikit-Learn model \(no sklearn classes inside\)"
    with pytest.raises(ValueError, match=message):
        model_files.check_framework("Scikit-Learn", ["collections.OrderedDict"])
    with pytest.raises(ValueError, match="XGBoost"):
        model_files.check_framework("XGBoost", ["sklearn.svm._classes.SVC"])
    model_files.check_framework("LightGBM", [])


def test_validate_model_file():
    data = fake_pickle(LOGISTIC, "LogisticRegression")
    assert model_files.validate_model_file("model.pkl", data, "Scikit-Learn") == {
        "file_type": "pickle",
        "size_bytes": 58,
        "modules": ["sklearn"],
        "scan_complete": True,
    }
    with pytest.raises(ValueError, match="unsafe code: os.system"):
        model_files.validate_model_file("evil.pkl", fake_pickle("os", "system"), "Scikit-Learn")


def test_read_capped_stops_one_byte_over_the_limit():
    upload = io.BytesIO(b"x" * 1000)
    data = model_files.read_capped(upload, 10)
    assert len(data) == 11
    assert upload.tell() == 11  # the rest of the file was never read
    with pytest.raises(ValueError, match="larger than 100 MB"):
        model_files.check_size(len(model_files.read_capped(io.BytesIO(b"x" * (model_files.MAX_MODEL_BYTES + 5)), model_files.MAX_MODEL_BYTES)))
