"""The freeze: until plan 07's takeover, config/ and datasets/ are jaws's at the pinned release.

An upgrade PR re-runs these at its new tag. Each failure names a section or a count.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tests.conftest import JAWS_SOURCE, REPO_ROOT, platform_document


def _platform_is_jaws_s_but_the_hub_s(ours: dict[str, Any], theirs: dict[str, Any]) -> bool:
    """The hub's copy may add its own entry after jaws's, and name itself the hub."""
    # pytest prints the arguments of a frame that raises, and these hold the IDs.
    __tracebackhide__ = True
    first = theirs["repositories"]
    extra = [entry["repository"] for entry in ours["repositories"][len(first) :]]
    rest = {"repositories", "hub"}
    return (
        ours["repositories"][: len(first)] == first
        and extra in ([], [ours["hub"]["repository"]])
        and theirs.get("hub") in (None, ours["hub"])
        and {k: v for k, v in ours.items() if k not in rest}
        == {k: v for k, v in theirs.items() if k not in rest}
    )


def test_the_configuration_is_jaws_s_but_the_hub_s_own_sections() -> None:
    """The freeze (spec 6.10): every section is jaws's at the pinned release, but brand."""
    ours, theirs = platform_document(), platform_document(JAWS_SOURCE / "config")
    differing = sorted(
        section
        for section in set(ours) | set(theirs)
        if section not in ("brand", "platform") and ours.get(section) != theirs.get(section)
    )
    if not _platform_is_jaws_s_but_the_hub_s(ours["platform"], theirs["platform"]):
        differing.append("platform")
    if differing:
        pytest.fail(f"config/ differs from jaws's in {', '.join(differing)}", pytrace=False)


def _files(root: Path) -> dict[str, bytes]:
    """Every file under `root`, by its path relative to it."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def test_the_datasets_are_jaws_s() -> None:
    """The onboarded-dataset registry is jaws's at the pinned release, byte for byte."""
    ours, theirs = _files(REPO_ROOT / "datasets"), _files(JAWS_SOURCE / "datasets")
    differing = [path for path in set(ours) | set(theirs) if ours.get(path) != theirs.get(path)]
    if differing:
        pytest.fail(f"datasets/ differs from jaws's in {len(differing)} files", pytrace=False)
