"""Checks of the owner's own configuration that jaws's product tests used to make."""

from __future__ import annotations

import pytest

from tests.conftest import PLATFORM_CONFIG_DIR


def test_the_engine_s_old_project_name_is_gone() -> None:
    """The engine's project was `rusty-chess` until 2026-11-15; the old name is gone."""
    text = "".join(path.read_text() for path in sorted(PLATFORM_CONFIG_DIR.glob("*.yaml")))
    if "rusty-chess" in text:
        pytest.fail("a config/ file still names the engine's old project", pytrace=False)
