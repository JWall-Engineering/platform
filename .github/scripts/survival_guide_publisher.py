"""Publish the Guide's same-run build using the platform's private, pinned release inputs."""

import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from runpy import run_path
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = "/jwall/core/cs-survival-guide"
BUNDLE = f"{ROOT}/publisher:2"
BUNDLE_SHA256 = "78bba992081e925e7ddf808ffa59850af9f503269ff08c07d5c54ef99c680ab8"
MANAGED_BUNDLE = f"{ROOT}/publisher-managed:1"
MANAGED_BUNDLE_SHA256 = "feb77e5876910b9b4a05d6f6be7b0c9b4e03f5f5e63cd7df00df0bcafb12051e"
BASELINE_TAG = "v0.15.4"
SITE_URL = "https://survival-guide.jwall.engineering/"
REPO_URL = "https://github.com/jwallace145/cs-survival-guide"

write_owner_configuration = run_path(str(Path(__file__).with_name("site_publisher_inputs.py")))["write_owner_configuration"]


def command(*args):
    """The public job log must never receive provider errors, previews or plan contents."""
    return subprocess.run(
        args, check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ).stdout


def parameter(name):
    response = command(
        "aws", "ssm", "get-parameter", "--name", name, "--with-decryption", "--output", "json"
    )
    return json.loads(response)["Parameter"]["Value"].encode()


def approved_plan(tag, plan_path, baseline_digest):
    raw = plan_path.read_bytes()
    plan = json.loads(raw)
    build = plan["build"]
    if "index.html" not in build:
        raise ValueError("missing site home page")
    if tag == BASELINE_TAG:
        digests = command("jq", "-cS", ".build", plan_path)
        before = plan["before"]
        live = {key: value["sha256"] for key, value in before["owned"].items()}
        if (
            hashlib.sha256(digests).hexdigest() != baseline_digest
            or live != build
            or before["other"]
            or plan["request"]["binding"].get("owned_paths") != ["**"]
            or plan["ownership"]["files"] != build
        ):
            raise ValueError("baseline differs")
        return plan

    # Parameter Store allows fewer characters than valid Git tag names.
    key = (
        tag
        if re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag)
        else ("v-hash-" + hashlib.sha256(tag.encode()).hexdigest())
    )
    permit = json.loads(parameter(f"{ROOT}/approvals/{key}"))
    approved_id = permit["plan_id"]
    if not re.fullmatch("[0-9a-f]{32}", approved_id):
        raise ValueError("invalid permit")
    # Core generates a random plan ID for each preview, used for invalidation idempotency.
    # Recover the operator's reviewed bytes by changing exactly that field in the fresh plan.
    fresh_id = plan["id"]
    if not re.fullmatch("[0-9a-f]{32}", fresh_id):
        raise ValueError("invalid plan")
    field = f'\n  "id": "{fresh_id}",\n'.encode()
    if raw.count(field) != 1:
        raise ValueError("unsupported plan encoding")
    reviewed = raw.replace(field, f'\n  "id": "{approved_id}",\n'.encode())
    if hashlib.sha256(reviewed).hexdigest() != permit["plan_sha256"]:
        raise ValueError("plan differs from approval")
    plan_path.write_bytes(reviewed)
    plan["id"] = approved_id
    return plan


def check_public(build):
    pages = [
        "index.html",
        *(key for key in build if key.startswith("reference/") and key.endswith("/index.html")),
    ]
    for key in pages:
        url = SITE_URL + quote(key.removesuffix("index.html"), safe="/")
        req = Request(url, headers={"Accept-Encoding": "identity"})
        with urlopen(req, timeout=20) as response:
            if (
                response.status != 200
                or response.geturl() != url
                or hashlib.file_digest(response, "sha256").hexdigest() != build[key]
            ):
                raise ValueError("public content differs")
    return len(pages)


def main():
    tag = os.environ["RELEASE_TAG"]
    check_only = os.environ.get("CHECK_ONLY") == "true"
    if check_only and tag != BASELINE_TAG:
        print("Only the release baseline can be verified in read-only mode.", file=sys.stderr)
        return 1
    command("git", "check-ref-format", f"refs/tags/{tag}")
    runner = Path(os.environ["RUNNER_TEMP"])
    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir=runner) as private:
        work = Path(private)
        stage = "load the platform configuration"
        try:
            managed = os.environ.get("MANAGED_HOSTING") == "true"
            bundle_name, expected_digest = (
                (MANAGED_BUNDLE, MANAGED_BUNDLE_SHA256) if managed else (BUNDLE, BUNDLE_SHA256)
            )
            bundle = parameter(bundle_name)
            if hashlib.sha256(bundle).hexdigest() != expected_digest:
                raise ValueError("bundle digest mismatch")
            config = json.loads(bundle)
            platform = work / "platform.hcl"
            binding = work / "binding.json"
            write_owner_configuration(work, config["platform_files_zlib"], inline=managed)
            binding.write_text(json.dumps(config["binding"]))
            if config["binding"]["url"] != SITE_URL:
                raise ValueError("unexpected site URL")
            if bool(config["binding"].get("managed_hosting")) != managed:
                raise ValueError("hosting binding mode differs")
            plan_path = work / "plan.json"
            cli = runner / "jaws-core"
            args = (
                "--platform",
                platform,
                "--project",
                runner / "guide-project/project.hcl",
                "--repository",
                REPO_URL,
                "--deployment",
                "publish",
                "--artifact",
                runner / "guide-artifact",
                "--s3-binding",
                binding,
                "--plan",
                plan_path,
            )

            stage = "preview the tagged build against the live origin"
            command(cli, "preview", *args)
            stage = "match the live preview to the platform approval"
            plan = approved_plan(tag, plan_path, config["build_sha256"])
            digest = hashlib.sha256(plan_path.read_bytes()).hexdigest()
            # Print only the opaque digest. An operator keeps the changed release's plan locally.
            print(f"Verified plan SHA-256 {digest}", flush=True)
            if check_only:
                stage = "verify the public home page and Reference pages"
                pages = check_public(plan["build"])
                print(f"Verified read-only rehearsal for {len(plan['build'])} unchanged files.")
                print(f"Verified {pages} public pages on the existing hostname.")
                return 0
            stage = "publish the approved plan and verify the origin"
            receipt = command(cli, "publish", *args).decode()
            count = re.search(r": (\d+) file\(s\) changed in this invocation$", receipt, re.M)
            if not count:
                raise ValueError("unexpected Core receipt")
            changed = int(count[1])
            if changed:
                stage = "confirm the distribution invalidation"
                invalidation = re.search(r", invalidation ([A-Za-z0-9_-]+): (\w+)$", receipt, re.M)
                if not invalidation:
                    raise ValueError("missing invalidation")
                if invalidation[2] != "Completed":
                    command(
                        "aws",
                        "cloudfront",
                        "wait",
                        "invalidation-completed",
                        "--distribution-id",
                        config["binding"]["distribution_id"],
                        "--id",
                        invalidation[1],
                    )
            stage = "verify the public home page and Reference pages"
            pages = check_public(plan["build"])
            stage = "record the publication receipt"
            with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
                summary.write(
                    f"## Survival Guide publication\n\nRelease <code>{html.escape(tag)}</code>\n\n"
                    f"Core `{os.environ['CORE_TAG']}` verified {len(plan['build'])} build files "
                    f"and {len(plan['before']['other'] or [])} retained keys at the origin. "
                    f"Files changed: {changed}. Public pages verified: {pages}.\n\n"
                    f"Plan SHA-256 `{digest}`.\n"
                )
        except Exception:
            # Subprocess errors may identify private SSM parameters, bindings or owned paths.
            print(f"Could not {stage}. Inspect the private operator workspace.", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
