"""Free-tier Cloud IDE constraints: <=25 files, <=32 KB each, supported types,
Python 3.11-compatible syntax, and pure modules free of LEAN/3rd-party imports."""
import ast
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLOUD = os.path.join(ROOT, "qc_cloud")
PURE = ("strategy_config.py", "signal_rules.py", "spread_rules.py",
        "execution_rules.py", "audit_utils.py")
FILES = sorted(f for f in os.listdir(CLOUD) if not f.startswith((".", "__pycache__")))


def test_file_count_and_types():
    assert len(FILES) <= 25
    assert all(os.path.splitext(f)[1] in (".py", ".ipynb", ".cs", ".html", ".css")
               for f in FILES), FILES
    assert "main.py" in FILES


@pytest.mark.parametrize("name", FILES)
def test_file_size_under_32kb(name):
    assert os.path.getsize(os.path.join(CLOUD, name)) < 32 * 1024


@pytest.mark.parametrize("name", [f for f in FILES if f.endswith(".py")])
def test_python_311_syntax(name):
    with open(os.path.join(CLOUD, name), encoding="utf-8") as fh:
        ast.parse(fh.read(), filename=name, feature_version=(3, 11))


@pytest.mark.parametrize("name", PURE)
def test_pure_modules_have_no_lean_or_thirdparty_imports(name):
    with open(os.path.join(CLOUD, name), encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    allowed = {"hashlib", "json", "datetime", "math"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            mods = [(node.module or "").split(".")[0]]
        else:
            continue
        for m in mods:
            assert m in allowed, "%s imports %s" % (name, m)


def test_no_broker_or_live_code():
    banned = ("set_live_mode", "alpaca", "BrokerageName.ALPACA", "lean cloud push")
    for name in FILES:
        with open(os.path.join(CLOUD, name), encoding="utf-8") as fh:
            src = fh.read().lower()
        for word in banned:
            assert word.lower() not in src, (name, word)
