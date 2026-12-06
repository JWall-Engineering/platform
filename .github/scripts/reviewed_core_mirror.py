"""Apply an immutable operator approval inside the private caller's workflow run."""

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import zlib
from pathlib import Path
from runpy import run_path

shared = run_path(str(Path(__file__).with_name("reviewed_core_site_publisher.py")))


def publish(approval, work, checkout):
    source = os.environ["SOURCE_SHA"]
    repository = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}"
    command = shared["command"]
    if approval["source_commit"] != source or approval["repository"] != repository:
        raise ValueError("caller repository or source commit differs from the approval")
    caller = os.environ["GITHUB_SHA"]
    command("git", "-C", checkout, "merge-base", "--is-ancestor", source, caller)
    project_hcl = command("git", "-C", checkout, "show", f"{caller}:jaws.hcl")
    if project_hcl != approval["project_hcl"].encode("utf-8"):
        raise ValueError("caller project declaration differs from the approval")

    plan_bytes = zlib.decompress(base64.b64decode(approval["plan_zlib"], validate=True))
    plan_digest = hashlib.sha256(plan_bytes).hexdigest()
    if plan_digest != approval["plan_sha256"]:
        raise ValueError("saved plan digest differs")
    plan = json.loads(plan_bytes)
    request = plan["request"]
    binding = approval["binding"]
    physical = request["destination"]
    physical_fields = ("bucket", "region", "expected_bucket_owner")
    if (
        plan["format"] != "jaws-mirror-s3/v1"
        or request["commit"] != source
        or request["binding"]["repository"] != repository
        or request["binding"]["destination"] != binding["destination"]
        or any(physical[field] != binding[field] for field in physical_fields)
    ):
        raise ValueError("saved plan destination or source differs from the protected binding")

    shared["write_owner_configuration"](work, approval["owner_files_zlib"])
    cli = shared["install_core"](work, approval["core_tag"], approval["core_archive_sha256"])
    project = work / "project.hcl"
    project.write_bytes(project_hcl)
    plan_file = work / "plan.json"
    plan_file.write_bytes(plan_bytes)
    binding_file = work / "binding.json"
    binding_file.write_text(json.dumps(binding), encoding="utf-8")
    args = [
        cli,
        "mirror",
        "apply",
        "--platform",
        work / "platform.hcl",
        "--project",
        project,
        "--repository",
        repository,
        "--job",
        request["binding"]["job"],
        "--source",
        checkout,
        "--commit",
        source,
        "--s3-binding",
        binding_file,
        "--plan",
        plan_file,
        "--plan-sha256",
        plan_digest,
    ]
    if int(os.environ["GITHUB_RUN_ATTEMPT"]) > 1:
        args.append("--resume")
    receipt = command(*args).decode()
    changed = re.search(r": (\d+) file\(s\) changed, 0 removals$", receipt, re.M)
    if not changed:
        raise ValueError("missing verified Core mirror receipt")
    return len(plan["build"]), int(changed[1]), plan_digest


def main():
    os.umask(0o077)
    try:
        approval, approval_digest = shared["read_approval"]()
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as private:
            checkout = Path("mirror-source").resolve()
            files, changed, plan_digest = publish(approval, Path(private), checkout)
        print(f"Verified {files} mirrored files. Files changed: {changed}. Removals: 0.")
        print(f"Approval SHA-256 {approval_digest}. Plan SHA-256 {plan_digest}.")
    except (
        KeyError,
        OSError,
        ValueError,
        TypeError,
        subprocess.SubprocessError,
        tarfile.TarError,
        zlib.error,
    ):
        print("The reviewed mirror failed. Check the private operator receipt.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
