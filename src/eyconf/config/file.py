"""Default file-based configuration class.

Allows to generate, validate and load a yaml configuration file based
on a dataclass schema.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import is_dataclass
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    TypeVar,
)

import yaml

from eyconf.asdict import asdict_with_aliases
from eyconf.generate_yaml import dataclass_to_yaml
from eyconf.loader import CustomTagLoader
from eyconf.utils import (
    merge_dicts,
)
from eyconf.validation.backends import Validator

from .base import Config

if TYPE_CHECKING:
    from _typeshed import DataclassInstance

# Needs the string escaping to work at runtime as _typeshed is not a real module
D = TypeVar("D", bound="DataclassInstance")

log = logging.getLogger(__name__)

# Placeholder names accept both lowercase and uppercase letters
_ENV_VAR_PATTERN = re.compile(
    r"\$\$|\$\{(?P<name>[A-Za-z_][A-Za-z0-9_]*)(?::-(?P<fallback>[^}]*))?\}"
)


class EYConf(Config[D]):
    """Configuration class.

    This class is used to generate a default configuration file from a schema
    represented by a dataclass.

    It allows to generate, validate and load a configuration file.
    """

    path: Path
    enable_env_replace: bool
    enable_custom_tags: bool

    def __init__(
        self,
        schema: type[D],
        validator: Validator[D] | None = None,
        enable_env_replace: bool = True,
        enable_custom_tags: bool = True,
    ):
        if not is_dataclass(schema) or not isinstance(schema, type):
            raise ValueError(
                "Schema must be a dataclass class. Instances are not supported yet."
            )
        self.path = self.get_file()
        self._schema = schema
        self.enable_env_replace = enable_env_replace
        self.enable_custom_tags = enable_custom_tags

        # Bootstrap config
        if not self.path.exists():
            self._write_default()

        super().__init__(self._load_as_dict_with_defaults(), self._schema, validator)

    @staticmethod
    def get_file() -> Path:
        """Get the path to the configuration file."""
        return (
            Path(os.environ.get("EYCONF_CONFIG_FILE", "./config.yaml"))
            .expanduser()
            .resolve()
        )

    def reset(self):
        """Reset the configuration file to the default values.

        This will overwrite the existing configuration file!
        """
        self._write_default()
        self._data = self._validator.validate_and_construct(
            self._load_as_dict_with_defaults(),
            self._schema,
        )

    def reload(self):
        """Reload the configuration by reloading and validating the file."""
        self._data = self._validator.validate_and_construct(
            self._load_as_dict_with_defaults(),
            self._schema,
        )

    def __repr__(self) -> str:
        """Return a custom string representation of the configuration object."""
        class_name = type(self).__name__
        memory_address = hex(id(self))
        prefix = f"<{class_name} object at {memory_address} loaded from {self.path.absolute()}>:\n"

        return f"{prefix}{self.__str__()}"

    # ------------------ Helpers for file generation and loading ----------------- #

    def default_yaml(self) -> str:
        """Return the configs' defaults (inferred from schema) as yaml.

        You may overwrite this method to customize the default configuration
        generation.
        """
        return dataclass_to_yaml(self._schema)

    def _write_default(self):
        """Generate default yaml configuration."""
        if self.path.exists():
            log.warning(f"Configuration file {self.path} already exists. Overwriting!")

        yaml_str = self.default_yaml()
        os.makedirs(self.path.parent, exist_ok=True)
        with open(self.path, "w") as f:
            f.write(yaml_str)
            f.write("\n")  # Add a newline at the end of the file
        log.info(f"Configuration file created at '{self.path.absolute()}'")

    def _load_as_dict_with_defaults(self) -> dict:
        """Load the configuration file and merge default values from schema."""
        log.info(f"Loading config file: {self.path.absolute()}")

        if not self.path.exists():
            raise FileNotFoundError(
                f"Configuration file '{self.path.absolute()}' not found. Please generate"
                " with `write_default()`."
            )

        # We load the schema first to allow for sane default merging
        # -> Load defaults, then merge with file contents
        try:
            default_data: dict = asdict_with_aliases(self._schema())
        except TypeError:
            log.exception(
                "Schema dataclass has required fields without defaults. Consider using "
                "field with default_factory or default in your schema."
            )
            raise

        with open(self.path) as file:
            # TODO: Handle scanner errors
            yaml_text = file.read()
            if self.enable_env_replace:
                yaml_text = _interpolate_environment_variables(yaml_text)
            loader = CustomTagLoader if self.enable_custom_tags else yaml.SafeLoader
            data = merge_dicts(
                default_data,
                yaml.load(yaml_text, Loader=loader),
                priority="b",
            )

        return data


def _interpolate_environment_variables(text: str) -> str:
    """Substitute supported environment placeholders in raw YAML text."""

    def substitute(match: re.Match[str]) -> str:
        if match.group(0) == "$$":
            return "$"

        name, fallback = match.group("name"), match.group("fallback")
        value = os.environ.get(name)
        if fallback is not None and not value:
            value = fallback
        elif value is None:
            raise ValueError(f"Environment variable {name} is not set")

        if name.upper().endswith("_FILE"):
            path = Path(value)
            try:
                contents = path.read_text()
            except (OSError, UnicodeError) as error:
                raise ValueError(
                    f"Unable to read file for environment variable {name}"
                ) from error

            contents = contents.strip()
            if not contents:
                log.warning("File for environment variable %s is empty", name)
            return contents

        return value

    return _ENV_VAR_PATTERN.sub(substitute, text)
