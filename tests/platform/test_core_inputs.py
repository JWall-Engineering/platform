"""Exercise only local Git blobs and synthetic owner inputs. No provider access."""

import base64
import json
import subprocess
import zlib
from runpy import run_path

import pytest

from tests.conftest import REPO_ROOT

scripts = REPO_ROOT / ".github/scripts"
mirror = run_path(str(scripts / "reviewed_core_mirror.py"))
write_owner = mirror["shared"]["write_owner_configuration"]
legacy = "accounts identities onboarding organizations pipelines resource_types sites"
current = (
    "accounts applications environments identities infrastructure organizations pipelines sites"
)


def archive(payload):
    return base64.b64encode(zlib.compress(payload))


def owner_map(names, prefix=""):
    files = {prefix + "platform.hcl": "entry\r\n"}
    files.update({f"{prefix}registries/{name}.hcl": name for name in names.split()})
    return files


@pytest.mark.parametrize("prefix", ["", ".jaws/"])
@pytest.mark.parametrize("names", ["", legacy, current])
def test_owner_inputs(tmp_path, prefix, names):
    files = owner_map(names, prefix)
    write_owner(tmp_path, archive(json.dumps(files).encode()), inline=not names)
    actual = {
        str(path.relative_to(tmp_path)): path.read_bytes().decode()
        for path in tmp_path.rglob("*")
        if path.is_file()
    }
    assert actual == owner_map(names)


@pytest.mark.parametrize("inline", [True, False])
def test_invalid_owner_map_writes_nothing(tmp_path, inline):
    files = owner_map(current, ".jaws/")
    missing = files.copy()
    missing.pop(".jaws/registries/accounts.hcl")
    for bad in [
        {},
        missing,
        files | {"platform.hcl": "other"},
        files | {".jaws/registries/onboarding.hcl": "extra"},
        missing | {"registries/accounts.hcl": "mixed"},
        files | {".jaws/../project.hcl": "project"},
        files | {".jaws/platform.hcl": None},
        owner_map(current if inline else ""),
    ]:
        with pytest.raises(ValueError):
            write_owner(tmp_path, archive(json.dumps(bad).encode()), inline=inline)
    with pytest.raises(ValueError, match="duplicate"):
        write_owner(tmp_path, archive(b'{"platform.hcl":"x","platform.hcl":"y"}'), inline=inline)
    with pytest.raises(ValueError, match="archive"):
        write_owner(tmp_path, archive(b'{"platform.hcl":"x"}')[:-4], inline=inline)
    assert not list(tmp_path.iterdir())


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args]).decode().strip()


def commit(repo):
    git(repo, "add", "-A")
    git(
        repo,
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "-c",
        "commit.gpgSign=false",
        "commit",
        "-qm",
        "fixture",
    )
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def checkout(tmp_path):
    repo = tmp_path / "source"
    repo.mkdir()
    git(repo, "init", "-q")
    (repo / "content").write_text("reviewed")
    return repo


@pytest.mark.parametrize("path", ["jaws.hcl", ".jaws/jaws.hcl"])
def test_reviewed_mirror_reads_the_caller_tree(checkout, path, tmp_path, monkeypatch):
    source = commit(checkout)
    file = checkout / path
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(b"caller\r\n")
    caller = commit(checkout)
    file.write_bytes(b"local edit")
    assert mirror["caller_declaration"](checkout, caller) == b"caller\r\n"
    monkeypatch.setenv("SOURCE_SHA", source)
    monkeypatch.setenv("GITHUB_SHA", caller)
    monkeypatch.setenv("GITHUB_REPOSITORY", "example/repo")
    approval = dict(
        source_commit=source, repository="https://github.com/example/repo", project_hcl="local edit"
    )
    with pytest.raises(ValueError, match="differs from the approval"):
        mirror["publish"](approval, tmp_path, checkout)
    approval["project_hcl"] = "caller\r\n"
    approval["plan_zlib"] = archive(b"changed plan")
    approval["plan_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="plan digest"):
        mirror["publish"](approval, tmp_path, checkout)


@pytest.mark.parametrize(
    "bad",
    [
        "missing",
        "both",
        "link",
        "parent",
        "directory",
        "other",
        "mixed",
        "linked-only",
        "root-link",
    ],
)
def test_mirror_rejects_ambiguous_or_invalid_paths(checkout, bad):
    hidden = checkout / ".jaws"
    if bad in ("both", "link", "parent", "directory", "mixed"):
        (checkout / "jaws.hcl").write_text("legacy")
    if bad == "root-link":
        (checkout / "jaws.hcl").symlink_to("content")
    if bad == "parent":
        hidden.symlink_to("elsewhere")
    else:
        hidden.mkdir()
        if bad == "both":
            (hidden / "jaws.hcl").write_text("canonical")
        if bad in ("link", "linked-only"):
            (hidden / "jaws.hcl").symlink_to("../content")
        if bad == "directory":
            (hidden / "jaws.hcl").mkdir()
            (hidden / "jaws.hcl/other").touch()
        if bad in ("other", "mixed"):
            (hidden / "project.hcl").touch()
    with pytest.raises(ValueError):
        mirror["caller_declaration"](checkout, commit(checkout))
