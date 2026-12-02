"""Tests for configuration validation exceptions."""

from __future__ import annotations

import subprocess
import sys

from eyconf.validation import ConfigurationError, MultiConfigurationError


def test_import_without_backends():
    """Exceptions must import without optional validation backends."""
    code = """
import builtins

_real_import = builtins.__import__

def _blocked_import(name, *args, **kwargs):
    if name.split(".")[0] in {"pydantic", "jsonschema"}:
        raise ImportError(f"blocked {name}")
    return _real_import(name, *args, **kwargs)

builtins.__import__ = _blocked_import

from eyconf.validation import ConfigurationError

assert str(ConfigurationError("boom")) == "boom"
"""
    subprocess.run([sys.executable, "-c", code], check=True)


class TestConfigurationError:
    """Tests for the ConfigurationError exception."""

    def test_str_without_section(self):
        error = ConfigurationError("Simple error")

        assert str(error) == "Simple error"

    def test_str_with_section(self):
        error = ConfigurationError("Complex error", section="api.config")

        assert str(error) == "Complex error in section 'api.config'"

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
