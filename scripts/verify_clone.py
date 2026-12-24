"""Verify installation from a clean local Git clone with a separately supplied ZIP."""

from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
BRANCH = subprocess.check_output(
    ["git", "branch", "--show-current"], cwd=ROOT, text=True
).strip()
PROOF = ROOT / "results/final_polish/clone_verification.json"
if PROOF.exists():
    raise FileExistsError(
        "Clone proof exists; archive the run before starting a new one"
    )
target = Path(tempfile.mkdtemp(prefix="retail-graduation-clone-")) / "repository"
logs = ROOT / "test-artifacts" / "final_polish_clone" / str(time.time_ns())
logs.mkdir(parents=True, exist_ok=True)
checks = []


def run(name, args, cwd, expected=0):
    with (logs / (name + ".log")).open("w", encoding="utf8") as handle:
        result = subprocess.run(
            [str(a) for a in args],
            cwd=cwd,
            stdout=handle,
            stderr=subprocess.STDOUT,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
    checks.append(dict(check=name, exit_code=result.returncode, expected=expected))
    if (expected == 0 and result.returncode != 0) or (
        expected != 0 and result.returncode == 0
    ):
        raise RuntimeError(f'{name} failed; see {logs/(name+".log")}')


run("clone", ["git", "clone", "--no-hardlinks", "--branch", BRANCH, ROOT, target], ROOT)
commit = subprocess.check_output(
    ["git", "rev-parse", "HEAD"], cwd=target, text=True
).strip()
raw = target / "data/raw/dataset.zip"
raw.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(ROOT / "data/raw/dataset.zip", raw)
run("venv", [sys.executable, "-m", "venv", target / ".venv"], target)
python = (
    target / ".venv/Scripts/python.exe"
    if os.name == "nt"
    else target / ".venv/bin/python"
)
run("install", [python, "-m", "pip", "install", "-r", "requirements-lock.txt"], target)
run("pip_check", [python, "-m", "pip", "check"], target)
run("bootstrap", [python, "-m", "src.bootstrap"], target)
run("overwrite_refused", [python, "-m", "src.bootstrap"], target, expected=1)
run("pytest", [python, "-m", "pytest", "-q"], target)
run(
    "typecheck",
    [
        python,
        "-m",
        "mypy",
        "app.py",
        *[
            str(path.relative_to(target))
            for path in sorted((target / "src").glob("ui_*.py"))
        ],
        "--follow-imports=silent",
        "--ignore-missing-imports",
    ],
    target,
)
log = (logs / "streamlit.log").open("w", encoding="utf8")
server = subprocess.Popen(
    [
        str(python),
        "-m",
        "streamlit",
        "run",
        "app.py",
        "--server.headless=true",
        "--server.address=127.0.0.1",
        "--server.port=8767",
        "--server.enableAgentApi=true",
    ],
    cwd=target,
    stdout=log,
    stderr=subprocess.STDOUT,
    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
)
try:
    for _ in range(80):
        try:
            with urllib.request.urlopen(
                "http://127.0.0.1:8767/_stcore/health", timeout=1
            ) as r:
                if r.read() == b"ok":
                    break
        except Exception:
            time.sleep(0.5)
    else:
        raise RuntimeError("Clean clone Streamlit health check failed")
    req = urllib.request.Request(
        "http://127.0.0.1:8767/_stcore/agent/interact",
        data=b"{}",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        snapshot = json.load(r)
    assert snapshot["status"] == "ready"
    checks.append(dict(check="streamlit_health_and_real_runtime", status="passed"))
finally:
    server.terminate()
    server.wait(timeout=20)
    log.close()
result = dict(
    source="clean local Git clone of committed final branch",
    branch=BRANCH,
    commit=commit,
    location=str(target),
    supplied_raw_zip=True,
    logs=str(logs.relative_to(ROOT)),
    checks=checks,
    pytest=(logs / "pytest.log").read_text(encoding="utf8"),
)
PROOF.parent.mkdir(parents=True, exist_ok=True)
PROOF.write_text(json.dumps(result, indent=2), encoding="utf8")
print(json.dumps(result, indent=2))
