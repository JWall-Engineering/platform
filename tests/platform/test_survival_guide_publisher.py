"""Verify exact plan approval before the Guide's publisher can modify the origin."""

import hashlib
import importlib.util
import json
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT

SPEC = importlib.util.spec_from_file_location(
    "publisher", REPO_ROOT / ".github/scripts/survival_guide_publisher.py"
)
publisher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(publisher)


@pytest.mark.parametrize("check_only", ["true", "false"])
def test_baseline_session_limits_writes_to_the_private_record(check_only):
    script = REPO_ROOT / ".github/scripts/site_publisher_inputs.py"
    record = "arn:aws:s3:::example-private-state/survival-guide/publisher.json"
    policy = json.loads(subprocess.check_output([sys.executable, "-I", script, record, check_only]))
    reads, *writes = policy["Statement"]
    assert "s3:GetObject" in reads["Action"]
    assert "s3:GetBucketVersioning" in reads["Action"]
    assert set(reads["Action"]).isdisjoint(
        {"s3:*", "s3:PutObject", "s3:DeleteObject", "cloudfront:CreateInvalidation"}
    )
    if check_only == "true":
        assert writes == []
    else:
        assert writes == [{"Effect": "Allow", "Action": "s3:PutObject", "Resource": record}]


@pytest.fixture
def preview(tmp_path):
    path = tmp_path / "plan.json"
    path.write_text(
        json.dumps(
            {
                "id": "f" * 32,
                "request": {"binding": {"owned_paths": ["**"]}},
                "ownership": {"files": {"index.html": "a" * 64}},
                "destination": {"site": "example"},
                "build": {"index.html": "a" * 64},
                "before": {
                    "owned": {"index.html": {"sha256": "a" * 64, "version_id": "original"}},
                    "other": [],
                },
            },
            indent=2,
        )
        + "\n"
    )
    return path


def test_baseline_requires_all_owned_bytes_and_no_retained_keys(preview):
    digest = hashlib.sha256(publisher.command("jq", "-cS", ".build", preview)).hexdigest()
    plan = publisher.approved_plan(publisher.BASELINE_TAG, preview, digest)
    for change in ("retained", "missing", "bytes", "different build", "scope"):
        altered = json.loads(json.dumps(plan))
        if change == "retained":
            altered["before"]["other"].append("retained.html")
        elif change == "missing":
            altered["ownership"]["files"].clear()
        elif change == "scope":
            altered["request"]["binding"]["owned_paths"] = ["index.html"]
        elif change == "bytes":
            altered["before"]["owned"]["index.html"]["sha256"] = "b" * 64
        else:
            altered["build"]["index.html"] = "b" * 64
        preview.write_text(json.dumps(altered))
        with pytest.raises(ValueError):
            publisher.approved_plan(publisher.BASELINE_TAG, preview, digest)


@pytest.mark.parametrize("tag", ["v1.1.0", "release/v1.1.0-rc.1"])
def test_changed_release_reconstitutes_exact_reviewed_plan_and_rejects_drift(
    preview, monkeypatch, tag
):
    original = preview.read_bytes()
    approved = original.replace(b"f" * 32, b"e" * 32)
    permit = {"plan_id": "e" * 32, "plan_sha256": hashlib.sha256(approved).hexdigest()}

    def approval(name):
        expected = (
            "v1.1.0" if tag == "v1.1.0" else "v-hash-" + hashlib.sha256(tag.encode()).hexdigest()
        )
        assert name == f"{publisher.ROOT}/approvals/{expected}"
        return json.dumps(permit).encode()

    monkeypatch.setattr(publisher, "parameter", approval)
    publisher.approved_plan(tag, preview, "")
    assert preview.read_bytes() == approved
    for before, after in [
        (b"original", b"changed"),
        (b"example", b"elsewhere"),
        (b"a" * 64, b"b" * 64),
    ]:
        preview.write_bytes(original.replace(before, after))
        with pytest.raises(ValueError, match="differs from approval"):
            publisher.approved_plan(tag, preview, "")


def test_origin_receipt_with_an_empty_retained_inventory(tmp_path, preview, monkeypatch):
    plan = json.loads(preview.read_bytes())
    plan["before"]["other"] = None  # Core serializes a nil retained-key slice as JSON null.
    raw = json.dumps(plan).encode()
    baseline = hashlib.sha256(publisher.command("jq", "-cS", ".build", preview)).hexdigest()
    bundle = json.dumps(
        {
            "platform_files_zlib": "",
            "binding": {"url": publisher.SITE_URL},
            "build_sha256": baseline,
        }
    ).encode()
    monkeypatch.setattr(publisher, "BUNDLE_SHA256", hashlib.sha256(bundle).hexdigest())
    monkeypatch.setattr(publisher, "parameter", lambda name: bundle)
    monkeypatch.setattr(publisher, "write_owner_configuration", lambda *args: None)
    monkeypatch.setattr(publisher, "check_public", lambda build: len(build))
    original_command = publisher.command
    calls = []

    def commands(binary, *args):
        if binary == tmp_path / "jaws-core":
            calls.append(args[0])
            if args[0] == "preview":
                args[-1].write_bytes(raw)
                return b"private preview"
            return b"Verified S3 origin for guide/publish: 0 file(s) changed in this invocation\n"
        return original_command(binary, *args)

    monkeypatch.setattr(publisher, "command", commands)
    for key, value in {
        "RELEASE_TAG": publisher.BASELINE_TAG,
        "RUNNER_TEMP": str(tmp_path),
        "CORE_TAG": "v0.13.0",
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
    }.items():
        monkeypatch.setenv(key, value)
    assert publisher.main() == 0
    assert calls == ["preview", "publish"]
    summary = (tmp_path / "summary").read_text()
    assert "0 retained keys" in summary
    assert "Files changed: 0" in summary
