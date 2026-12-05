"""Publish the main site's same-run build using the platform's private, pinned release inputs."""

import base64
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = "/jwall/core/main-site"
BUNDLE = f"{ROOT}/publisher:3"
BUNDLE_SHA256 = "f7d0f228c08afb765b1c5a81ea35ed50a7ee0d78516cfe1b895df5c12d9e862d"
BASELINE_TAG = "v1.32.1"
SITE_URL = "https://jwall.engineering/"
REPO_URL = "https://github.com/JWall-Engineering/site"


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


def write_owner_configuration(work, encoded):
    """Materialize only the reviewed Contract entry point and its registry files."""
    files = json.loads(zlib.decompress(base64.b64decode(encoded, validate=True)))
    paths = {
        "platform.hcl",
        "registries/accounts.hcl",
        "registries/identities.hcl",
        "registries/onboarding.hcl",
        "registries/organizations.hcl",
        "registries/pipelines.hcl",
        "registries/resource_types.hcl",
        "registries/sites.hcl",
    }
    if files.keys() != paths:
        raise ValueError("unexpected owner files")
    (work / "registries").mkdir()
    for name, contents in files.items():
        (work / name).write_text(contents, encoding="utf-8")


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
            or set(plan["request"]["binding"]["owned_files"]) != set(build)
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
    routes = {key: (200, digest) for key, digest in build.items()}
    routes[""] = (200, build["index.html"])
    for key, digest in build.items():
        if key.endswith("/index.html"):
            route = key.removesuffix("/index.html")
            routes[route] = routes[f"{route}/"] = (200, digest)
    routes["jaws-main-site-publisher-missing"] = (404, build["404.html"])
    for path, (status, digest) in routes.items():
        url = SITE_URL + quote(path, safe="/")
        req = Request(url, headers={"Accept-Encoding": "identity"})
        try:
            response = urlopen(req, timeout=20)
        except HTTPError as error:
            response = error
        with response:
            if (
                response.status != status
                or response.geturl() != url
                or hashlib.file_digest(response, "sha256").hexdigest() != digest
            ):
                raise ValueError("public response differs")
    return len(build)


def main():
    tag = os.environ["RELEASE_TAG"]
    command("git", "check-ref-format", f"refs/tags/{tag}")
    runner = Path(os.environ["RUNNER_TEMP"])
    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir=runner) as private:
        work = Path(private)
        stage = "load the platform configuration"
        try:
            bundle = parameter(BUNDLE)
            if hashlib.sha256(bundle).hexdigest() != BUNDLE_SHA256:
                raise ValueError("bundle digest mismatch")
            config = json.loads(bundle)
            platform = work / "platform.hcl"
            binding = work / "binding.json"
            write_owner_configuration(work, config["platform_files_zlib"])
            binding.write_text(json.dumps(config["binding"]))
            if config["binding"]["url"] != SITE_URL:
                raise ValueError("unexpected site URL")
            plan_path = work / "plan.json"
            cli = runner / "jaws-core"
            args = (
                "--platform",
                platform,
                "--project",
                runner / "site-project/project.hcl",
                "--repository",
                REPO_URL,
                "--deployment",
                "publish",
                "--artifact",
                runner / "site-artifact",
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
            if os.environ["CHECK_ONLY"] == "true":
                if tag != BASELINE_TAG:
                    raise ValueError("only the release baseline can be rehearsed")
                print(f"Verified read-only rehearsal for {len(plan['build'])} unchanged files.")
                return 0
            stage = "publish the approved plan and verify the origin"
            receipt = command(cli, "publish", *args).decode()
            count = re.search(r": (\d+) file\(s\) changed in this invocation$", receipt, re.M)
            if not count:
                raise ValueError("unexpected Core receipt")
            changed = int(count[1])
            if tag == BASELINE_TAG and changed:
                raise ValueError("the baseline changed")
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
            stage = "verify the public site and existing error routing"
            pages = check_public(plan["build"])
            stage = "record the publication receipt"
            with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
                summary.write(
                    f"## J. Wall Engineering publication\n\nRelease <code>{html.escape(tag)}</code>\n\n"
                    f"Core `{os.environ['CORE_TAG']}` verified {len(plan['build'])} build files "
                    f"and {len(plan['before']['other'] or [])} retained keys at the origin. "
                    f"Files changed: {changed}. Public objects verified: {pages}.\n\n"
                    f"Plan SHA-256 `{digest}`.\n"
                )
        except Exception:
            # Subprocess errors may identify private SSM parameters, bindings or owned paths.
            print(f"Could not {stage}. Inspect the private operator workspace.", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
