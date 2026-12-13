"""Prepare protected inputs and the restricted baseline publisher session."""

import base64
import json
import sys
import zlib


def baseline_policy(state_arn, check_only):
    statements = [
        {
            "Effect": "Allow",
            "Action": [
                "ssm:GetParameter",
                "kms:Decrypt",
                "s3:GetObject",
                "s3:ListBucket",
                "s3:GetBucketVersioning",
                "s3:GetBucketOwnershipControls",
                "s3:GetBucketObjectLockConfiguration",
                "cloudfront:GetDistribution",
            ],
            "Resource": "*",
        }
    ]
    if not check_only:
        statements.append({"Effect": "Allow", "Action": "s3:PutObject", "Resource": state_arn})
    return {"Version": "2012-10-17", "Statement": statements}


# An owner bundle is a closed file map. Never extract arbitrary paths or merge layouts.
COMMON = {"accounts", "identities", "organizations", "pipelines", "sites"}
LEGACY = COMMON | {"onboarding", "resource_types"}
CURRENT = COMMON | {"applications", "environments", "infrastructure"}


def unique_files(pairs):
    files = dict(pairs)
    if len(files) != len(pairs):
        raise ValueError("duplicate owner file")
    return files


def write_owner_configuration(work, encoded, *, inline=False):
    decoder = zlib.decompressobj()
    raw = decoder.decompress(base64.b64decode(encoded, validate=True))
    if not decoder.eof or decoder.unused_data:
        raise ValueError("invalid owner archive")
    files = json.loads(raw, object_pairs_hook=unique_files)
    if not isinstance(files, dict) or not all(isinstance(text, str) for text in files.values()):
        raise ValueError("expected owner file contents")

    # Keep the explicit Core path in the private workspace stable for old binaries.
    prefix = ".jaws/" if ".jaws/platform.hcl" in files else ""
    profiles = [set()] if inline else [LEGACY, CURRENT]
    for registries in profiles:
        paths = {"platform.hcl", *(f"registries/{name}.hcl" for name in registries)}
        if files.keys() == {prefix + path for path in paths}:
            break
    else:
        raise ValueError("unexpected owner files")

    if not inline:
        (work / "registries").mkdir()
    for path in sorted(paths):
        with (work / path).open("xb") as target:
            target.write(files[prefix + path].encode("utf-8"))


if __name__ == "__main__":
    state_arn, check_only = sys.argv[1:]
    if check_only not in ("true", "false"):
        raise ValueError("expected true or false for the check-only input")
    print(json.dumps(baseline_policy(state_arn, check_only == "true"), separators=(",", ":")))
