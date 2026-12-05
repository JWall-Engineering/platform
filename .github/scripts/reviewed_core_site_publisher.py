"""Publish a same-run site artifact against an operator-approved saved Core plan."""

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zlib
from pathlib import Path
from runpy import run_path

write_owner_configuration = run_path(str(Path(__file__).with_name("site_publisher_inputs.py")))[
    "write_owner_configuration"
]


def command(*args):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout


def read_approval():
    name = os.environ["APPROVAL_PARAMETER"]
    version = os.environ["APPROVAL_VERSION"]
    if not re.fullmatch(r"/[a-zA-Z0-9/_-]+", name) or not re.fullmatch(r"[1-9][0-9]*", version):
        raise ValueError("invalid approval identifier")
    response = command(
        "aws", "ssm", "get-parameter", "--name", f"{name}:{version}", "--with-decryption",
        "--output", "json", "--no-cli-pager",
    )
    parameter = json.loads(response)["Parameter"]
    if parameter["Name"] != name or parameter["Version"] != int(version) or parameter["Type"] != "SecureString":
        raise ValueError("the approval is not the requested protected version")
    raw = parameter["Value"].encode("utf-8")
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def install_core(work, tag, digest):
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("unrecognized Core release pin")
    name = f"jaws-core-{tag}-linux-amd64.tar.gz"
    archive = work / name
    command(
        "curl", "--fail", "--silent", "--show-error", "--location", "--proto", "=https", "--max-time", "90",
        "--output", archive, f"https://github.com/Jaws-Platform/core/releases/download/{tag}/{name}",
    )
    with archive.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != digest:
            raise ValueError("Core archive digest differs")
    cli = work / "jaws-core"
    with tarfile.open(archive, "r:gz") as bundle:
        # The release contains the executable jaws and a jaws-core symlink.
        # Core selects its standalone command set by the installed filename.
        member = bundle.getmember("jaws")
        if not member.isfile():
            raise ValueError("missing regular Core executable")
        with bundle.extractfile(member) as source, cli.open("xb") as target:
            shutil.copyfileobj(source, target)
    cli.chmod(0o700)
    return cli


def publish(approval, work, runner):
    source = os.environ["SOURCE_SHA"]
    repository = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}"
    project = runner / "site-project/project.hcl"
    if (
        not re.fullmatch(r"[0-9a-f]{40}", source)
        or source != approval["source_commit"]
        or repository != approval["repository"]
        or hashlib.sha256(project.read_bytes()).hexdigest() != approval["project_sha256"]
    ):
        raise ValueError("caller, build commit or project declaration differs from the review")
    cli = install_core(work, approval["core_tag"], approval["core_archive_sha256"])
    write_owner_configuration(work, approval["owner_files_zlib"])
    binding = work / "binding.json"
    binding.write_text(json.dumps(approval["binding"]), encoding="utf-8")
    plan_file = work / "plan.json"
    plan_bytes = zlib.decompress(base64.b64decode(approval["plan_zlib"], validate=True))
    plan_file.write_bytes(plan_bytes)
    plan = json.loads(plan_bytes)
    if plan["request"]["repository"] != repository or not plan["request"]["binding"]["private_site"]:
        raise ValueError("the approval must describe this private site's publication")
    receipt = command(
        cli, "publish", "--platform", work / "platform.hcl", "--project", project,
        "--repository", repository, "--deployment", "publish", "--artifact", runner / "site-artifact",
        "--s3-binding", binding, "--plan", plan_file, "--resume",
    ).decode("utf-8")
    changed = re.search(r": (\d+) file\(s\) changed in this invocation$", receipt, re.M)
    if not changed:
        raise ValueError("missing Core origin receipt")
    refresh = re.search(r"^CloudFront distribution [^,]+, invalidation ([A-Za-z0-9_-]+): (\w+)$", receipt, re.M)
    if refresh and refresh[2] != "Completed":
        command(
            "aws", "cloudfront", "wait", "invalidation-completed", "--distribution-id",
            plan["destination"]["distribution_id"], "--id", refresh[1], "--no-cli-pager",
        )
    return len(plan["build"]), int(changed[1]), hashlib.sha256(plan_bytes).hexdigest()


def main():
    os.umask(0o077)
    runner = Path(os.environ["RUNNER_TEMP"])
    try:
        approval, approval_hash = read_approval()
        with tempfile.TemporaryDirectory(dir=runner) as private:
            files, changed, plan_hash = publish(approval, Path(private), runner)
        print(f"Verified {files} files at the origin. Files changed: {changed}.")
        print(f"Approval SHA-256 {approval_hash}. Plan SHA-256 {plan_hash}.")
    except (KeyError, OSError, ValueError, TypeError, subprocess.SubprocessError, tarfile.TarError, zlib.error):
        print("The reviewed publication could not be verified or completed. Check the private operator receipt.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
