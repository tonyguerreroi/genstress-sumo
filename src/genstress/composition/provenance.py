"""Phase 7C-4C: deterministic Git and configuration provenance.

No network operations, commits, or writes are performed by this module.
"""

from pathlib import Path
import hashlib
import os
import platform
import re
import subprocess


SCHEMA_VERSION = "1.0"
REFERENCE_TAG = "genstress-v1-phase7b"
CONFIGURATION_FILE = "configs/genstress/genstress_v1.yaml"
OBJECT_ID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


class ProvenanceError(RuntimeError):
    """Raised when strict generation cannot establish provenance."""


def _git(root, *args):
    env = os.environ.copy()
    # Prevent inherited repository/index overrides from selecting another repo.
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                "GIT_NAMESPACE", "GIT_PREFIX"):
        env.pop(key, None)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_NO_LAZY_FETCH"] = "1"
    try:
        return subprocess.run(
            ["git", "-C", str(root), *args],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False, timeout=30, env=env,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def _git_bytes(root, *args):
    result = _git(root, *args)
    if result is None or result.returncode != 0:
        return None
    return result.stdout


def _git_text(root, *args):
    value = _git_bytes(root, *args)
    return None if value is None else value.decode("utf-8", errors="replace").strip()


def _is_repo_root(root):
    top = _git_text(root, "rev-parse", "--show-toplevel")
    return bool(top) and Path(top).resolve() == Path(root).resolve()


def _is_oid(value):
    return isinstance(value, str) and OBJECT_ID.fullmatch(value) is not None


def _is_sha256(value):
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _lf(data):
    # Normalize only CRLF; do not strip whitespace or change YAML semantics.
    return data.replace(b"\r\n", b"\n")


def _tag_commit(root):
    value = _git_text(root, "rev-parse", "--verify", f"refs/tags/{REFERENCE_TAG}^{{commit}}")
    return value if _is_oid(value) else None


def capture_provenance(project_root):
    """Capture working-tree metadata; unavailable is never treated as clean."""
    root = Path(project_root).resolve()
    commit = branch = tag_commit = None
    dirty = None
    status = "unavailable"

    if _is_repo_root(root):
        commit = _git_text(root, "rev-parse", "--verify", "HEAD^{commit}")
        if not _is_oid(commit):
            commit = None
        branch = _git_text(root, "symbolic-ref", "--quiet", "--short", "HEAD")
        tag_commit = _tag_commit(root)
        changes = _git_bytes(root, "status", "--porcelain=v1", "-z",
                             "--untracked-files=all", "--ignore-submodules=none")
        if commit is not None and changes is not None:
            dirty = bool(changes)
            status = "dirty" if dirty else "clean"

    try:
        config = (root / CONFIGURATION_FILE).read_bytes()
    except OSError:
        config = None

    return {
        "schema_version": SCHEMA_VERSION,
        "git_commit": commit,
        "git_branch": branch,
        "git_dirty": dirty,
        "git_status": status,
        "reference_tag": REFERENCE_TAG,
        "reference_tag_commit": tag_commit,
        "python_version": platform.python_version(),
        "configuration_file": CONFIGURATION_FILE,
        "configuration_sha256": _digest(config) if config is not None else None,
        "configuration_lf_sha256": _digest(_lf(config)) if config is not None else None,
    }


def verify_provenance(project_root, record):
    """Return (code, message) pairs for strict historical provenance failures.

    Does not compare historical HEAD/branch or Python version with today's.
    Git and the reference tag are local trust anchors, not signatures.
    A clean record is a claim about generation time, not proof of execution.
    """
    root = Path(project_root).resolve()
    failures = []

    def require(ok, code, message):
        if not ok:
            failures.append((code, message))
        return bool(ok)

    if not require(isinstance(record, dict), "record", "Missing or invalid provenance object"):
        return tuple(failures)

    require(record.get("schema_version") == SCHEMA_VERSION, "schema", "Unsupported provenance schema")
    require(record.get("git_status") == "clean" and record.get("git_dirty") is False,
            "clean", "Generation was not recorded as Git-clean")
    require("git_branch" in record and (record["git_branch"] is None or
            (isinstance(record["git_branch"], str) and bool(record["git_branch"]))),
            "branch", "Invalid branch metadata")
    version = record.get("python_version")
    require(isinstance(version, str) and re.fullmatch(r"\d+\.\d+\.\d+(?:[A-Za-z0-9.+-]*)", version) is not None,
            "python", "Invalid Python version metadata")
    require(record.get("reference_tag") == REFERENCE_TAG, "tag", "Unexpected reference tag")
    require(record.get("configuration_file") == CONFIGURATION_FILE,
            "config_path", "Unexpected configuration path")
    raw_hash = record.get("configuration_sha256")
    lf_hash = record.get("configuration_lf_sha256")
    require(_is_sha256(raw_hash), "config_raw_hash", "Invalid raw configuration SHA256")
    require(_is_sha256(lf_hash), "config_lf_hash", "Invalid LF configuration SHA256")
    commit = record.get("git_commit")
    tag_commit = record.get("reference_tag_commit")
    valid_commit = require(_is_oid(commit), "commit", "Missing or invalid full commit ID")
    valid_tag = require(_is_oid(tag_commit), "tag_commit", "Missing or invalid reference commit ID")

    if not require(_is_repo_root(root), "repository", "Local Git repository unavailable or incorrect root"):
        return tuple(failures)

    if valid_tag:
        require(_tag_commit(root) == tag_commit, "tag_identity", "Local reference tag differs or is missing")

    commit_exists = False
    if valid_commit:
        resolved = _git_text(root, "rev-parse", "--verify", f"{commit}^{{commit}}")
        commit_exists = require(resolved == commit, "commit_exists", "Recorded commit not found locally")

    if commit_exists and valid_tag:
        relation = _git(root, "merge-base", "--is-ancestor", tag_commit, commit)
        require(relation is not None and relation.returncode == 0,
                "ancestry", "Reference commit is not a verified ancestor")

    if commit_exists:
        # Read the historical blob, never the current working-tree YAML.
        blob = _git_bytes(root, "show", f"{commit}:{CONFIGURATION_FILE}")
        if require(blob is not None, "config_blob", "Configuration not found in recorded commit"):
            canonical = _lf(blob)
            require(_digest(canonical) == lf_hash, "config_history", "LF SHA256 differs from historical configuration")
            # Accept normal LF/CRLF checkout representations and exact blob.
            possible = {_digest(blob), _digest(canonical),
                        _digest(canonical.replace(b"\n", b"\r\n"))}
            require(raw_hash in possible if isinstance(raw_hash, str) else False,
                    "config_raw_history", "Raw SHA256 does not match a supported checkout representation")

    return tuple(failures)


def require_clean_provenance(project_root, record):
    failures = verify_provenance(project_root, record)
    if failures:
        raise ProvenanceError("Strict provenance rejected: " + "; ".join(
            f"{code}: {message}" for code, message in failures
        ))
