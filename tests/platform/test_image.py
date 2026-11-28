"""The hub's image: the pinned Jaws release, with the configuration and the datasets."""

from __future__ import annotations

import re

from tests.conftest import REPO_ROOT, pinned_release


def _instructions() -> list[str]:
    """The Dockerfile's instructions: comments dropped, continuation lines joined."""
    joined: list[str] = []
    pending = ""
    for raw in (REPO_ROOT / "Dockerfile").read_text().splitlines():
        line = raw.strip()
        if not pending and (not line or line.startswith("#")):
            continue
        if line.endswith("\\"):
            pending += line[:-1].strip() + " "
            continue
        joined.append(" ".join((pending + line).split()))
        pending = ""
    return joined


def test_the_image_is_the_pinned_release_with_the_configuration_and_the_datasets() -> None:
    name, tag, digest = pinned_release()
    assert re.fullmatch(r"public\.ecr\.aws/[a-z0-9][a-z0-9._-]*/jaws", name)
    assert [i.split()[0] for i in _instructions()] == ["FROM", "LABEL", "COPY", "COPY"]
    assert _instructions()[0] == f"FROM {name}:{tag}@{digest}"
    assert _instructions()[2:] == [
        "COPY config/ /etc/jaws/config/",
        "COPY datasets/ /etc/jaws/datasets/",
    ]


def test_only_the_configuration_and_the_datasets_enter_the_build() -> None:
    lines = (REPO_ROOT / ".dockerignore").read_text().splitlines()
    assert [line for line in lines if line and not line.startswith("#")] == [
        "*",
        "!config",
        "!datasets",
    ]
