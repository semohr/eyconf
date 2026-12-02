"""Exceptions raised during configuration validation."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

try:
    from jsonschema import ValidationError as JsonSchemaError  # type: ignore
except ImportError:
    JsonSchemaError = Any  # type: ignore[misc, assignment]

try:
    from pydantic import ValidationError as PydanticError  # type: ignore
except ImportError:
    PydanticError = Any  # type: ignore[misc, assignment]

__all__ = ["ConfigurationError", "MultiConfigurationError"]

_PYDANTIC_MESSAGE_TEMPLATES: dict[str, str] = {
    "unexpected_keyword_argument": (
        "Additional properties are not allowed ('{field}' was unexpected)"
    ),
    "missing": "'{field}' is a required property",
}


class ConfigurationError(Exception):
    """Exception raised for configuration validation errors.

    Parameters
    ----------
    message : str
        Human-readable error message.
    section : str | None
        Dotted path to the field that caused the error.
    """

    def __init__(
        self,
        message: str = "Configuration error",
        section: str | None = None,
    ):
        self.message = message
        self.section = section
        super().__init__(self.message)

    def __str__(self) -> str:
        """Return the error message, including the section when available."""
        if self.section:
            return f"{self.message} in section '{self.section}'"
        return self.message

    @classmethod
    def from_jsonschema_errors(
        cls, error: JsonSchemaError | list[JsonSchemaError]
    ) -> ConfigurationError:
        """Create an error from one or more jsonschema validation errors.

        Parameters
        ----------
        error : ValidationError | list[ValidationError]
            A single validation error or a list of validation errors.

        Returns
        -------
        ConfigurationError
            A single error for one validation error, or a
            :class:`MultiConfigurationError` for multiple errors.
        """
        if isinstance(error, list):
            errors = [
                cls(
                    e.message,
                    ".".join(str(p) for p in e.path) or None,
                )
                for e in error
            ]
            if len(errors) == 1:
                return errors[0]
            return MultiConfigurationError(errors)

        return cls(
            error.message,
            ".".join(str(p) for p in error.path) or None,
        )

    @classmethod
    def from_pydantic_errors(
        cls, error: PydanticError | list[PydanticError]
    ) -> ConfigurationError:
        """Create an error from one or more Pydantic validation errors.

        Parameters
        ----------
        error : ValidationError | list[ValidationError]
            A single validation error or a list of validation errors.

        Returns
        -------
        ConfigurationError
            A single error for one validation error, or a
            :class:`MultiConfigurationError` for multiple errors.
        """
        raw_errors: list[Any] = []
        if isinstance(error, list):
            for e in error:
                raw_errors.extend(e.errors())
        else:
            raw_errors = error.errors()

        config_errors: list[ConfigurationError] = []
        for e in raw_errors:
            loc = [str(p) for p in e["loc"]]
            path = ".".join(loc)
            field = loc[-1] if loc else ""
            parent_path = ".".join(loc[:-1])
            template = _PYDANTIC_MESSAGE_TEMPLATES.get(e["type"])
            if template is not None:
                msg = template.format(field=field)
                # These messages already name the field; use the parent path so
                # callers still get the enclosing section.
                section = parent_path or None
            else:
                msg = e["msg"]
                section = path if path else None
            config_errors.append(cls(msg, section))

        if len(config_errors) == 1:
            return config_errors[0]
        return MultiConfigurationError(config_errors)


class MultiConfigurationError(ConfigurationError):
    """Exception raised when validation produces multiple errors."""

    def __init__(self, errors: list[ConfigurationError]):
        self.errors = errors
        super().__init__("Multiple configuration errors")

    def __str__(self) -> str:
        """Return a numbered list of all validation errors."""
        if not self.errors:
            return "No configuration errors"

        error_lines = [f"{i}. {error}" for i, error in enumerate(self.errors, 1)]
        return f"Found {len(self.errors)} configuration error(s):\n" + "\n".join(
            error_lines
        )

    def __len__(self) -> int:
        """Return the number of errors."""
        return len(self.errors)

    def __getitem__(self, index: int) -> ConfigurationError:
        """Return the error at the given index."""
        return self.errors[index]

    def __iter__(self) -> Iterator[ConfigurationError]:
        """Iterate over all errors."""
        return iter(self.errors)
