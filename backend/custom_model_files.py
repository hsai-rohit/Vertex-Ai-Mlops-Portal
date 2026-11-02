"""Module 4 Method 2: checks the custom predictor, requirements file, model artifact and container image URI without running them; the routes are in custom_models.py (piece 4).

predictor.py is only parsed with ast, never imported or run: it runs later inside the
serving container on Vertex AI, not on this server.
"""

import ast
import re

import model_files

MAX_PREDICTOR_BYTES = 1 * 1024 * 1024
MAX_REQUIREMENTS_BYTES = 100 * 1024

# pip package that must be pinned for each Framework choice ("Custom" has none, so no pin check).
FRAMEWORK_PACKAGES = {
    "Scikit-Learn": "scikit-learn",
    "XGBoost": "xgboost",
    "LightGBM": "lightgbm",
    "CatBoost": "catboost",
    "PyTorch": "torch",
    "TensorFlow": "tensorflow",
}

# No "/" or leading "." so the name can't point outside the model folder in GCS.
ARTIFACT_NAME_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$"

# <region>-docker.pkg.dev/<project>/<repository>/<image>, then :tag or @sha256:digest.
IMAGE_BASE_PATTERN = (
    r"[a-z0-9-]+-docker\.pkg\.dev/[a-z][a-z0-9-]{4,28}[a-z0-9]"
    r"/[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._/-]*"
)
IMAGE_TAG_PATTERN = r"(:[A-Za-z0-9_][A-Za-z0-9._-]{0,127}|@sha256:[a-f0-9]{64})"
IMAGE_PATTERN = "^" + IMAGE_BASE_PATTERN + IMAGE_TAG_PATTERN + "$"
IMAGE_NO_TAG_PATTERN = "^" + IMAGE_BASE_PATTERN + "$"

# package==version only: exact pins give the same versions at every build.
REQUIREMENT_PATTERN = (
    r"^([A-Za-z0-9][A-Za-z0-9._-]*)(\[[A-Za-z0-9._,-]+\])?\s*==\s*([A-Za-z0-9][A-Za-z0-9.+!_-]*)$"
)


def read_text(data, file_label, max_bytes, max_label):
    """The uploaded bytes as text, after the empty / size / UTF-8 checks."""
    if len(data) == 0:
        raise ValueError(f"{file_label} is empty")
    if len(data) > max_bytes:
        raise ValueError(f"{file_label} is larger than {max_label}")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"{file_label} must be UTF-8 text") from None


def top_level_function(tree, name):
    """The module-level 'def name' (not async, not inside a class), or None."""
    found = None
    for node in tree.body:
        # A later def replaces an earlier one when Python runs the file, so keep the last.
        if isinstance(node, ast.FunctionDef) and node.name == name:
            found = node
    return found


def positional_count(function):
    """How many positional arguments the function takes."""
    return len(function.args.posonlyargs) + len(function.args.args)


def imported_modules(tree):
    """Top-level names of every module the file imports (shown to the user, not checked)."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return sorted(names)


def parse_predictor(text):
    """predictor.py as an ast tree; parsing reads the code without running it."""
    try:
        return ast.parse(text, filename="predictor.py")
    except SyntaxError as error:
        # Null bytes give a SyntaxError with no line number on Python 3.11.4+.
        if error.lineno is None:
            raise ValueError(f"predictor.py could not be read as Python: {error}") from None
        raise ValueError(
            f"predictor.py has a syntax error on line {error.lineno}: {error.msg}"
        ) from None
    except (ValueError, RecursionError, MemoryError) as error:
        raise ValueError(f"predictor.py could not be read as Python: {error}") from None


def check_predictor(data):
    """predictor.py must define load(artifacts_dir) and predict(model, instances)."""
    text = read_text(data, "predictor.py", MAX_PREDICTOR_BYTES, "1 MB")
    tree = parse_predictor(text)
    load = top_level_function(tree, "load")
    if load is None or positional_count(load) < 1:
        raise ValueError("predictor.py must define load(artifacts_dir) as a top-level function")
    predict = top_level_function(tree, "predict")
    if predict is None or positional_count(predict) < 2:
        raise ValueError("predictor.py must define predict(model, instances) as a top-level function")
    return {"size_bytes": len(data), "functions": ["load", "predict"], "imports": imported_modules(tree)}


def normalize_package(name):
    """PEP 503 name: 'Light_GBM' and 'light.gbm' both become 'light-gbm'."""
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_requirement_line(line, n):
    """(normalized_name, version) from one non-empty line."""
    if line.startswith("-"):
        raise ValueError(f"requirements.txt line {n}: options like -r, -e and --index-url are not allowed")
    # Packages must come from PyPI, so the build can't download code from anywhere else.
    if "://" in line or "@" in line or line.startswith((".", "/")):
        raise ValueError(f"requirements.txt line {n}: URLs and file paths are not allowed")
    match = re.fullmatch(REQUIREMENT_PATTERN, line)
    if match is None:
        raise ValueError(f"requirements.txt line {n}: write it as package==version, e.g. numpy==1.26.4")
    return normalize_package(match.group(1)), match.group(3)


def parse_requirements(data):
    """Every package==version in requirements.txt, in file order."""
    text = read_text(data, "requirements.txt", MAX_REQUIREMENTS_BYTES, "100 KB")
    requirements = []
    seen = set()
    for n, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.split("#")[0].strip()
        if not line:
            continue
        name, version = parse_requirement_line(line, n)
        if name in seen:
            raise ValueError(f"requirements.txt lists {name} twice")
        seen.add(name)
        requirements.append((name, version))
    if not requirements:
        raise ValueError("requirements.txt lists no packages")
    return requirements


def requirement_texts(requirements):
    """The parsed pins written back as 'name==version' strings."""
    return [f"{name}=={version}" for name, version in requirements]


def check_framework_pin(framework, framework_version, requirements):
    """The chosen framework must be pinned at exactly the Framework Version from the form."""
    package = FRAMEWORK_PACKAGES.get(framework)
    if package is None:
        return
    pins = dict(requirements)
    if package not in pins:
        raise ValueError(f"requirements.txt must pin {package}=={framework_version} (Framework is {framework})")
    if pins[package] != framework_version:
        raise ValueError(
            f"requirements.txt pins {package}=={pins[package]} but Framework Version is {framework_version}"
        )


def check_artifact(filename, data):
    """Checks the model artifact; pickle files get the 4a scan, other files only size checks."""
    if not re.fullmatch(ARTIFACT_NAME_PATTERN, filename):
        raise ValueError(
            "Artifact file name must use only letters, digits, '.', '_' and '-' (max 100 characters)"
        )
    if filename.lower().endswith((".pkl", ".joblib")):
        # "Custom" has no framework classes to look for, so only the unsafe-code scan applies.
        return model_files.validate_model_file(filename, data, "Custom")
    model_files.check_size(len(data))
    return {"file_type": "other", "size_bytes": len(data)}


def check_image_uri(uri):
    """The custom container must be an Artifact Registry image pinned by tag or digest."""
    uri = uri.strip()
    if re.fullmatch(IMAGE_PATTERN, uri):
        return uri
    if re.fullmatch(IMAGE_NO_TAG_PATTERN, uri):
        raise ValueError("Container image needs a tag (:v1) or a digest (@sha256:...)")
    raise ValueError(
        "Container image must be an Artifact Registry image: "
        "<region>-docker.pkg.dev/<project>/<repository>/<image>:<tag>"
    )
