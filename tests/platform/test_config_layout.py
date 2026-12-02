"""The owner's own configuration (config/): its file layout, that it loads, and that a
configuration that doesn't is reported without its values."""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import NoReturn

import pytest
import yaml
from jaws.settings import load_document, load_settings

from tests.conftest import (
    PLATFORM_CONFIG_DIR,
    owner_values,
    platform_document,
    platform_settings,
    registry_entries,
)

#: Which file of config/ holds each section: jaws's, and the hub's own `brand`. Workflows
#: and scripts read some sections from their file with yq, so a section moves only with
#: its readers.
SECTION_FILES = {
    "aws": "aws.yaml",
    "projects": "projects.yaml",
    "state": "terraform.yaml",
    "context": "tool.yaml",
    "brand": "tool.yaml",
    "ecr": "tool.yaml",
    "dns": "sites.yaml",
    "platform": "platform.yaml",
    "bot": "bots.yaml",
    "tasks": "bots.yaml",
    "databricks": "databricks.yaml",
    "monitoring": "monitoring.yaml",
    "email": "email.yaml",
}


def _layout_problems(directory: Path) -> list[str]:
    """How the files under `directory` differ from SECTION_FILES. Only its sections are
    named. Any other key is counted, since it can be an owner value: a project key a
    one-indent slip dedents to the top level, say."""
    found: dict[object, list[str]] = {}
    for path in sorted(directory.glob("*.yaml")):
        for section in platform_document(path):
            found.setdefault(section, []).append(path.name)
    problems = [
        f"{section} belongs in {file} only" if section in found else f"no file holds {section}"
        for section, file in SECTION_FILES.items()
        if found.get(section) != [file]
    ]
    if unknown := len(set(found) - set(SECTION_FILES)):
        problems.append(f"{unknown} sections SECTION_FILES lacks")
    return problems


def test_every_section_is_in_its_file() -> None:
    if problems := _layout_problems(PLATFORM_CONFIG_DIR):
        pytest.fail(f"config/'s layout: {'; '.join(problems)}", pytrace=False)


def test_a_key_outside_section_files_is_counted_never_named(tmp_path: Path) -> None:
    (tmp_path / "tool.yaml").write_text("context: {}\nan-owner-key: {}\n")
    problems = _layout_problems(tmp_path)
    if any("an-owner-key" in problem for problem in problems):
        pytest.fail("the layout check names a key SECTION_FILES lacks", pytrace=False)
    if "1 sections SECTION_FILES lacks" not in problems:
        pytest.fail("the layout check doesn't count the key SECTION_FILES lacks", pytrace=False)


def test_the_owner_s_configuration_loads() -> None:
    if not platform_settings().projects:
        pytest.fail("config/ onboards no project", pytrace=False)


# The report checks plant a text in an error. They never re-raise that error, and never
# fail inside an `except`, where the failure would chain it: either way pytest prints it.


def _error_quotes(call: Callable[[], object], texts: Iterable[str]) -> bool:
    """Whether the error `call` raises quotes one of `texts`: False if it raises none."""
    # pytest prints the arguments of a frame that raises, and `texts` can be owner values.
    __tracebackhide__ = True
    try:
        call()
    except Exception as error:
        return any(text in str(error) for text in texts)
    return False


def _failure(call: Callable[[], object]) -> BaseException | str:
    """The failure `call` reports, or, if it reports none, what it did instead."""
    try:
        call()
    except pytest.fail.Exception as failure:
        return failure
    except Exception:
        return "let the error through"
    return "returned instead of failing"


def test_a_configuration_that_does_not_load_is_reported_without_its_values(
    tmp_path: Path,
) -> None:
    document = platform_document()
    values = owner_values(document)
    broken = copy.deepcopy(document)
    accounts, primary = registry_entries(broken), broken["aws"]["primary"]
    other = next(name for name in accounts if name != primary)
    # Two accounts with one ID: jaws's error quotes the ID, an owner value.
    accounts[other]["account_id"] = accounts[primary]["account_id"]
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(broken))
    if not _error_quotes(lambda: load_settings(path, environ={}), values):
        pytest.fail("the error quotes no owner value, so this check proves nothing", pytrace=False)
    report = _failure(lambda: platform_settings(path))
    if isinstance(report, str):
        pytest.fail(f"platform_settings {report}", pytrace=False)
    if leaked := [value for value in values if value in str(report)]:
        pytest.fail(f"the report holds {len(leaked)} owner values", pytrace=False)
    # pytest prints a chained error with the failure, and the ConfigError quotes values.
    if report.__context__ is not None or report.__cause__ is not None:
        pytest.fail("the report chains the ConfigError, which pytest prints", pytrace=False)


def test_a_configuration_that_does_not_parse_is_reported_without_its_text(
    tmp_path: Path,
) -> None:
    text = "a line the parser quotes"
    path = tmp_path / "config.yaml"
    # A second `: ` on one line: PyYAML's error quotes the line it stops at.
    path.write_text(f"aws:\n  primary: {text}: and more\n")
    if not _error_quotes(lambda: load_document(path), [text]):
        pytest.fail(
            "the error quotes none of the text, so this check proves nothing", pytrace=False
        )
    report = _failure(lambda: platform_document(path))
    if isinstance(report, str):
        pytest.fail(f"platform_document {report}", pytrace=False)
    if text in str(report):
        pytest.fail("the report quotes the document's text", pytrace=False)
    # pytest prints a chained error with the failure, and the parser's error quotes the text.
    if report.__context__ is not None or report.__cause__ is not None:
        pytest.fail("the report chains the parser's error, which pytest prints", pytrace=False)


@pytest.mark.parametrize(
    ("reader", "wrapper"),
    [("load_settings", platform_settings), ("load_document", platform_document)],
    ids=["platform_settings", "platform_document"],
)
def test_an_error_of_any_class_is_reported_without_its_text(
    monkeypatch: pytest.MonkeyPatch, reader: str, wrapper: Callable[[], object]
) -> None:
    """Not only a ConfigError: any error from the pinned release can quote the configuration."""
    text = "a value an unexpected error quotes"

    def raises(*_args: object, **_kwargs: object) -> NoReturn:
        raise TypeError(text)

    monkeypatch.setattr(f"tests.conftest.{reader}", raises)
    report = _failure(wrapper)
    if isinstance(report, str):
        pytest.fail(f"on a TypeError, {wrapper.__name__} {report}", pytrace=False)
    if text in str(report):
        pytest.fail(f"{wrapper.__name__}'s report quotes the error's text", pytrace=False)
    if report.__context__ is not None or report.__cause__ is not None:
        pytest.fail(f"{wrapper.__name__}'s report chains the error", pytrace=False)
