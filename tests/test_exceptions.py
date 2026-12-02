"""Tests for configuration validation exceptions."""

from __future__ import annotations

from jsonschema import ValidationError

from eyconf.validation import ConfigurationError, MultiConfigurationError


class TestConfigurationError:
    """Tests for the ConfigurationError exception."""

    def test_str_without_section(self):
        error = ConfigurationError("Simple error")

        assert str(error) == "Simple error"

    def test_str_with_section(self):
        error = ConfigurationError("Complex error", section="api.config")

        assert str(error) == "Complex error in section 'api.config'"

    def test_single_validation_error(self):
        original = ValidationError("Bad value", path=["api", "port"])

        error = ConfigurationError.from_validation_errors(original)

        assert not isinstance(error, MultiConfigurationError)
        assert error.message == "Bad value"
        assert error.section == "api.port"

    def test_single_item_list_returns_single_error(self):
        original = ValidationError("Bad value", path=["api", "port"])

        error = ConfigurationError.from_validation_errors([original])

        assert not isinstance(error, MultiConfigurationError)
        assert error.section == "api.port"

    def test_multiple_validation_errors(self):
        originals = [
            ValidationError("Bad value", path=["api", "port"]),
            ValidationError("Missing value", path=["db"]),
        ]

        error = ConfigurationError.from_validation_errors(originals)

        assert isinstance(error, MultiConfigurationError)
        assert [e.message for e in error] == ["Bad value", "Missing value"]
        assert [e.section for e in error] == ["api.port", "db"]

    def test_multi_error_is_configuration_error(self):
        error = MultiConfigurationError([ConfigurationError("Bad value")])

        assert isinstance(error, ConfigurationError)


class TestMultiConfigurationError:
    """Tests for the MultiConfigurationError exception."""

    def test_str(self):
        error = MultiConfigurationError(
            [
                ConfigurationError("Simple error"),
                ConfigurationError("Another simple error"),
            ]
        )

        assert str(error) == (
            "Found 2 configuration error(s):\n1. Simple error\n2. Another simple error"
        )

    def test_sequence_behavior(self):
        errors = [ConfigurationError("First"), ConfigurationError("Second")]
        error = MultiConfigurationError(errors)

        assert len(error) == 2
        assert error[0] is errors[0]
        assert list(error) == errors

    def test_empty(self):
        error = MultiConfigurationError([])

        assert str(error) == "No configuration errors"
        assert len(error) == 0
        assert list(error) == []
