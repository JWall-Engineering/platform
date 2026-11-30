"""The pinned Jaws release holds none of the platform's values and no `config/`.

Its fixture has every section the platform uses.
"""

from __future__ import annotations

import subprocess

import pytest

from tests.conftest import JAWS_SOURCE, owner_values, platform_document

#: The release's history, its design records, the maintainer's login (ruling 8),
#: Jaws's own release infrastructure, generated files.
EXEMPT = (
    "release-infra/",
    "CHANGELOG.md",
    "docs/superpowers/",
    ".github/CODEOWNERS",
    "uv.lock",
    "package-lock.json",
)

#: The hub's brand is its own; the release's fixture holds a neutral one.
OWN = ("brand",)


def _release_files() -> list[str]:
    listed = subprocess.run(
        ["git", "-C", str(JAWS_SOURCE), "ls-files"], capture_output=True, text=True, check=True
    ).stdout.splitlines()
    return [p for p in listed if not p.startswith(EXEMPT) and not p.endswith(".terraform.lock.hcl")]


def test_the_pinned_jaws_release_holds_no_owner_value() -> None:
    values = owner_values(platform_document())
    holding = []
    for path in _release_files():
        try:
            text = (JAWS_SOURCE / path).read_text()
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        if any(value in text for value in values):
            holding.append(path)
    if holding:
        pytest.fail(
            f"the pinned jaws release holds the platform's values in {holding}", pytrace=False
        )


def test_the_pinned_jaws_release_holds_no_configuration() -> None:
    if (JAWS_SOURCE / "config").exists():
        pytest.fail("the pinned jaws release holds a config/ folder", pytrace=False)


def test_the_pinned_release_s_fixture_has_every_section_the_platform_uses() -> None:
    fixture = platform_document(JAWS_SOURCE / "tests" / "fixtures" / "platform")
    missing = sorted(set(platform_document()) - set(fixture) - set(OWN))
    if missing:
        pytest.fail(
            f"the pinned jaws release's fixture lacks the sections {missing}", pytrace=False
        )
