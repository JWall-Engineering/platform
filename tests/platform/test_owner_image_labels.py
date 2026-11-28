"""The owner's engine labels stay in the owner's namespace."""

from __future__ import annotations

import pytest
from jaws import image

from tests.conftest import platform_settings


def test_the_owner_s_label_namespace_is_unchanged() -> None:
    zone = platform_settings().dns.zone
    unchanged = image.label_namespace(zone) == "engineering.jwall"
    if not unchanged:
        pytest.fail("the owner's image label namespace changed", pytrace=False)
