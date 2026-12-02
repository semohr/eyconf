"""Unit tests for the jsonschema-specific error conversion."""

from __future__ import annotations

from jsonschema import ValidationError

from eyconf.validation import MultiConfigurationError
from eyconf.validation.backends.json_schema import to_ConfigurationError


def test_single_error():
    error = ValidationError("Bad value", path=["api", "port"])

    result = to_ConfigurationError(error)

    assert not isinstance(result, MultiConfigurationError)
    assert result.message == "Bad value"
    assert result.section == "api.port"


def test_single_item_list():
    error = ValidationError("Bad value", path=["api", "port"])

    result = to_ConfigurationError([error])

    assert not isinstance(result, MultiConfigurationError)
    assert result.section == "api.port"


def test_multiple_errors():
    error = [
        ValidationError("Bad value", path=["api", "port"]),
        ValidationError("Missing value"),
    ]

    result = to_ConfigurationError(error)

    assert isinstance(result, MultiConfigurationError)
    assert [e.message for e in result] == ["Bad value", "Missing value"]
    assert [e.section for e in result] == ["api.port", None]
