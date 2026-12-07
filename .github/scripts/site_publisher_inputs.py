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


def write_owner_configuration(work, encoded, *, inline=False):
    files = json.loads(zlib.decompress(base64.b64decode(encoded, validate=True)))
    paths = {"platform.hcl"}
    if not inline:
        paths.update({
            "registries/accounts.hcl",
            "registries/identities.hcl",
            "registries/onboarding.hcl",
            "registries/organizations.hcl",
            "registries/pipelines.hcl",
            "registries/resource_types.hcl",
            "registries/sites.hcl",
        })
    if files.keys() != paths:
        raise ValueError("unexpected owner files")
    if not inline:
        (work / "registries").mkdir()
    for name, contents in files.items():
        (work / name).write_text(contents, encoding="utf-8")


if __name__ == "__main__":
    state_arn, check_only = sys.argv[1:]
    if check_only not in ("true", "false"):
        raise ValueError("expected true or false for the check-only input")
    print(json.dumps(baseline_policy(state_arn, check_only == "true"), separators=(",", ":")))
