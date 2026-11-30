"""The hub's own configuration: it names itself the hub, and carries JWall Engineering's brand.

Each failure names a field, never its value.
"""

from __future__ import annotations

import os

import pytest

from tests.conftest import BRAND, HUB, platform_settings


def test_the_hub_is_this_repository_and_the_only_one_trusted() -> None:
    platform = platform_settings().platform
    if platform.hub is None:
        pytest.fail("config/ names no platform.hub", pytrace=False)
    for field, value in HUB.items():
        if getattr(platform.hub, field) != value:
            pytest.fail(f"platform.hub.{field} is not the hub's", pytrace=False)
    repositories = [entry.repository for entry in platform.repositories]
    if repositories != ["JWall-Engineering/platform"]:
        pytest.fail("platform.repositories is not the hub's entry alone", pytrace=False)


@pytest.mark.skipif(
    os.environ.get("GITHUB_ACTIONS") != "true", reason="GitHub Actions sets the repository's IDs"
)
def test_the_hub_s_ids_are_this_repository_s() -> None:
    repositories = platform_settings().platform.repositories
    if not repositories:
        pytest.fail("platform.repositories has no first entry", pytrace=False)
    for field, variable in (
        ("owner_id", "GITHUB_REPOSITORY_OWNER_ID"),
        ("repository_id", "GITHUB_REPOSITORY_ID"),
    ):
        if getattr(repositories[0], field) != os.environ.get(variable):
            pytest.fail(f"platform.repositories[0].{field} is not {variable}", pytrace=False)


def test_the_brand_is_jwall_engineering_s() -> None:
    brand = platform_settings().brand
    for field, value in BRAND.items():
        if getattr(brand, field) != value:
            pytest.fail(f"brand.{field} is not JWall Engineering's", pytrace=False)


def test_the_platform_keeps_its_names_and_takes_its_organization() -> None:
    """The platform's own names and tags stay jaws's, bar its organization (D3)."""
    context = platform_settings().context
    if context.name_root != "jaws":
        pytest.fail("context.name_root is not jaws", pytrace=False)
    if context.managed_by != "JAWS":
        pytest.fail("context.managed_by is not JAWS", pytrace=False)
    if context.organization != "JWall-Engineering":
        pytest.fail("context.organization is not JWall-Engineering (D3)", pytrace=False)
    if context.tags != {}:
        pytest.fail(f"context.tags holds {len(context.tags)} tags, not none", pytrace=False)


def test_the_platform_has_retired_the_cli_image_repository() -> None:
    """The old private CLI image repository is gone."""
    if platform_settings().ecr.repository is not None:
        pytest.fail("ecr.repository is still set", pytrace=False)
