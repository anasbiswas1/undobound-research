"""Single commit step used identically across projects.

Usage from the console notebook or the last cell of any notebook:
    subprocess.run(["python", "tools/commit_cell.py", "message"])

What it does, in order: restores the Drive credentials file into the home folder and
sets the git identity; disables the reflog (Drive refuses writes to it); strips outputs
from every notebook under notebooks/; stages everything; commits if anything is staged;
pushes any unpushed commits, merging a remote-only initial commit if the remote was
created in the browser with its own first commit.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
NAME, EMAIL = "Md Anas Biswas", "anasbiswas@gmail.com"
REMOTE_URL = "https://github.com/anasbiswas1/undobound-research.git"


def run(cmd, check=False, **kw):
    print("$", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=REPO, text=True, capture_output=True, **kw)
    if r.stdout.strip():
        print(r.stdout.strip())
    if r.stderr.strip():
        print(r.stderr.strip())
    if check and r.returncode != 0:
        raise SystemExit(f"command failed: {' '.join(cmd)}")
    return r


def restore_credentials():
    """Same convention as the other projects: the token lives in the Drive project folder,
    under .secrets/git-credentials or as .git-credentials, and is copied to the home folder."""
    dst = Path.home() / ".git-credentials"
    for src in (REPO.parent / ".secrets" / "git-credentials", REPO.parent / ".git-credentials"):
        if src.exists():
            shutil.copyfile(src, dst)
            os.chmod(dst, 0o600)
            print(f"credentials restored from {src}")
            break
    else:
        print(f"no credentials file under {REPO.parent}; push will prompt or fail")
    run(["git", "config", "credential.helper", "store"])
    run(["git", "config", "user.name", NAME])
    run(["git", "config", "user.email", EMAIL])
    run(["git", "config", "core.logAllRefUpdates", "false"])


def strip_outputs():
    nbs = sorted((REPO / "notebooks").glob("*.ipynb"))
    if nbs:
        run([sys.executable, "-m", "jupyter", "nbconvert", "--ClearOutputPreprocessor.enabled=True",
             "--inplace", *[str(p) for p in nbs]])


def ensure_remote():
    r = run(["git", "remote", "get-url", "origin"])
    if r.returncode != 0:
        run(["git", "remote", "add", "origin", REMOTE_URL], check=True)


def current_branch() -> str:
    r = run(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    b = r.stdout.strip()
    return b if b and b != "HEAD" else "main"


def main(message: str):
    if not (REPO / ".git").exists():
        run(["git", "init", "-b", "main"], check=True)
    restore_credentials()
    ensure_remote()
    strip_outputs()
    run(["git", "add", "-A"])
    staged = run(["git", "diff", "--cached", "--quiet"]).returncode != 0
    if staged:
        run(["git", "commit", "-m", message], check=True)
    else:
        print("nothing new staged; pushing any unpushed commits")
    branch = current_branch()
    run(["git", "fetch", "origin", branch])
    behind = run(["git", "rev-list", "--count", f"HEAD..origin/{branch}"])
    if behind.returncode == 0 and behind.stdout.strip() not in ("", "0"):
        merged = run(["git", "merge", "--no-edit", "--allow-unrelated-histories", f"origin/{branch}"])
        if merged.returncode != 0:
            # a browser-created first commit usually clashes only on README.md: keep ours
            conflicts = run(["git", "diff", "--name-only", "--diff-filter=U"]).stdout.split()
            if conflicts:
                run(["git", "checkout", "--ours", "--", *conflicts])
                run(["git", "add", "-A"])
                run(["git", "commit", "--no-edit"], check=True)
            else:
                raise SystemExit("merge with the remote failed; resolve in the console notebook")
    pushed = run(["git", "push", "-u", "origin", branch])
    if pushed.returncode != 0:
        raise SystemExit("push failed (see output above); if it is an authentication error, "
                         "run the one-cell token fix and push again")
    run(["git", "log", "--oneline", "-3"])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "update")
