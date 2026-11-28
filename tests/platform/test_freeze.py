"""The freeze: until plan 07's takeover, config/ and datasets/ are jaws's at the pinned release.

An upgrade PR re-runs these at its new tag. Each failure names a section or a count.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tests.conftest import JAWS_SOURCE, REPO_ROOT, platform_document
from tests.platform.test_config_layout import SECTION_FILES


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


def _differences(ours: dict[str, Any], theirs: dict[str, Any]) -> list[str]:
    """Where the hub's configuration differs from jaws's. Only SECTION_FILES's sections are
    named. Any other key is counted, since it can be an owner value: a project key a
    one-indent slip dedents to the top level, say."""
    # pytest prints the arguments of a frame that raises, and these are the configuration.
    __tracebackhide__ = True
    known = set(SECTION_FILES)
    differing = sorted(
        section
        for section in known - {"brand", "platform"}
        if ours.get(section) != theirs.get(section)
    )
    if not _platform_is_jaws_s_but_the_hub_s(ours["platform"], theirs["platform"]):
        differing.append("platform")
    if ours_only := len(set(ours) - known - set(theirs)):
        differing.append(f"{ours_only} sections jaws's lacks")
    if theirs_only := len(set(theirs) - known - set(ours)):
        differing.append(f"{theirs_only} sections the hub lacks")
    if both := sum(ours[key] != theirs[key] for key in (set(ours) & set(theirs)) - known):
        differing.append(f"{both} sections outside SECTION_FILES")
    return differing


def test_the_configuration_is_jaws_s_but_the_hub_s_own_sections() -> None:
    """The freeze (spec 6.10): every section is jaws's at the pinned release, but brand."""
    ours, theirs = platform_document(), platform_document(JAWS_SOURCE / "config")
    if differing := _differences(ours, theirs):
        pytest.fail(f"config/ differs from jaws's in {', '.join(differing)}", pytrace=False)


def test_a_section_outside_section_files_is_counted_never_named() -> None:
    jaws, hub = {"repository": "Jaws-Platform/jaws"}, {"repository": "JWall-Engineering/platform"}
    ours = {"platform": {"repositories": [jaws, hub], "hub": hub}, "an-owner-key": {}}
    theirs = {"platform": {"repositories": [jaws]}, "another-owner-key": {}}
    ours["a-shared-owner-key"], theirs["a-shared-owner-key"] = {"value": 1}, {"value": 2}
    differing = _differences(ours, theirs)
    if any("owner-key" in difference for difference in differing):
        pytest.fail("the freeze check names a section SECTION_FILES lacks", pytrace=False)
    counted = ["1 sections jaws's lacks", "1 sections the hub lacks"]
    if differing != [*counted, "1 sections outside SECTION_FILES"]:
        pytest.fail(
            "the freeze check doesn't count the sections SECTION_FILES lacks", pytrace=False
        )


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
