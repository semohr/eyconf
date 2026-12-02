"""Exceptions raised during configuration validation."""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from jsonschema import ValidationError

__all__ = ["ConfigurationError", "MultiConfigurationError"]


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
    def from_validation_errors(
        cls, error: ValidationError | list[ValidationError]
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
