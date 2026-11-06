"""Module 4: checks an uploaded .pkl/.joblib model file without loading it.

The server never unpickles uploads; Vertex AI loads the model in its own serving container.
"""

import pickletools

MAX_MODEL_BYTES = 100 * 1024 * 1024

# Top-level modules a model file has no reason to import: they run commands,
# open files or sockets, or load more code.
UNSAFE_MODULES = {
    "os", "posix", "nt", "subprocess", "sys", "socket", "shutil",
    "importlib", "runpy", "ctypes", "pickle", "marshal",
}

# Builtins that run code or open files (checked for module "builtins" or "__builtin__").
UNSAFE_BUILTINS = {"eval", "exec", "compile", "open", "__import__", "getattr"}

# Other frameworks have no prebuilt Vertex container for pickle files;
# model_metadata.serving_image rejects them for Method 1 (use Method 2 instead).
FRAMEWORK_MODULES = {"Scikit-Learn": "sklearn", "XGBoost": "xgboost"}

# Opcodes that push a string onto the pickle stack.
STRING_OPCODES = {
    "SHORT_BINUNICODE", "BINUNICODE", "BINUNICODE8", "UNICODE",
    "SHORT_BINSTRING", "BINSTRING", "STRING",
}

NOT_A_PICKLE = (
    "This is not a pickle or joblib file (compressed joblib files are not supported: "
    "save with joblib.dump(model, path) without compress)"
)


def read_capped(file, max_bytes):
    """At most max_bytes + 1 bytes of an upload, so a huge file is never read into memory whole."""
    # One byte over the limit is enough for the size checks to say "too large".
    return file.read(max_bytes + 1)


def file_type_of(filename):
    """'pickle' or 'joblib' from the file extension."""
    name = filename.lower()
    if name.endswith(".pkl"):
        return "pickle"
    if name.endswith(".joblib"):
        return "joblib"
    raise ValueError("Only .pkl and .joblib files are supported")


def check_size(size_bytes):
    """Rejects empty files and files over 100 MB."""
    if size_bytes == 0:
        raise ValueError("The file is empty")
    if size_bytes > MAX_MODEL_BYTES:
        raise ValueError("The file is larger than 100 MB")


def check_pickle_header(data):
    """A pickle starts with the PROTO opcode (0x80) and a protocol number 2..5."""
    # Compressed joblib files start with zlib/gzip bytes instead, so they fail here too.
    if len(data) < 2 or data[0] != 0x80 or not 2 <= data[1] <= 5:
        raise ValueError(NOT_A_PICKLE)


def imported_names(data):
    """Every 'module.name' the pickle would import, plus whether the whole file was read."""
    names = []
    memo = {}       # memo index -> string stored there (None if not a string)
    pushed = []     # strings pushed so far, in order
    last_string = None  # string pushed by the previous opcode, if any
    try:
        for opcode, arg, _pos in pickletools.genops(data):
            op = opcode.name
            string_now = None
            # INST imports exactly like GLOBAL, so an unpickler would follow it too.
            if op in ("GLOBAL", "INST"):
                names.append(arg.replace(" ", ".", 1))
            elif op == "STACK_GLOBAL" and len(pushed) >= 2:
                names.append(f"{pushed[-2]}.{pushed[-1]}")
            elif op in STRING_OPCODES:
                string_now = arg
            elif op in ("GET", "BINGET", "LONG_BINGET"):
                string_now = memo.get(arg)
            elif op == "MEMOIZE":
                memo[len(memo)] = last_string
            elif op in ("PUT", "BINPUT", "LONG_BINPUT"):
                memo[arg] = last_string
            elif op == "STOP":
                break
            if string_now is not None:
                pushed.append(string_now)
            last_string = string_now
    except ValueError:
        # joblib writes raw numpy array bytes inside the file, which genops
        # can't read as opcodes; the classes come before them, so keep what we found.
        return unique(names), False
    return unique(names), True


def unique(names):
    """Names in their original order, without duplicates."""
    return list(dict.fromkeys(names))


def check_unsafe(names):
    """Raises on the first name that would import unsafe code."""
    for name in names:
        module, _, attr = name.rpartition(".")
        top = module.split(".")[0]
        unsafe_builtin = module in ("builtins", "__builtin__") and attr in UNSAFE_BUILTINS
        if top in UNSAFE_MODULES or unsafe_builtin:
            raise ValueError(f"The file would import unsafe code: {name}")


def check_framework(framework, names):
    """The file must contain at least one class from the chosen framework."""
    module = FRAMEWORK_MODULES.get(framework)
    if module is None:
        return
    if not any(name.startswith(module + ".") for name in names):
        raise ValueError(
            f"This file does not look like a {framework} model (no {module} classes inside)"
        )


def validate_model_file(filename, data, framework):
    """Runs every check and returns a short summary of the file."""
    file_type = file_type_of(filename)
    check_size(len(data))
    check_pickle_header(data)
    names, scan_complete = imported_names(data)
    check_unsafe(names)
    check_framework(framework, names)
    return {
        "file_type": file_type,
        "size_bytes": len(data),
        "modules": sorted({name.split(".")[0] for name in names}),
        "scan_complete": scan_complete,
    }
