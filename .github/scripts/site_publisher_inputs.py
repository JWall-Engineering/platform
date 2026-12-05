"""Materialize the reviewed private owner files for the site publisher."""

import base64
import json
import zlib


def write_owner_configuration(work, encoded):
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
