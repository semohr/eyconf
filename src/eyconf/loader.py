"""YAML loader with simple environment and file tags.

Supported tags:

- ``!env NAME``: value of the environment variable ``NAME``.
- ``!env:file NAME``: path stored in ``NAME``, read as a UTF-8 file.
- ``!file PATH``: contents of ``PATH``, read as a UTF-8 file.

File contents are stripped of surrounding whitespace. Relative paths resolve
against the current working directory.
"""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from yaml.constructor import ConstructorError

__all__ = ["CustomTagLoader"]


class CustomTagLoader(yaml.SafeLoader):
    """Safe YAML loader with ``!env`` and ``!file`` tags."""


def _construct(loader: CustomTagLoader, node: yaml.ScalarNode) -> str:
    """Resolve ``!env``, ``!env:file``, and ``!file``."""
    value = loader.construct_scalar(node).strip()
    if not value:
        raise ConstructorError(
            None, None, f"{node.tag} requires a value", node.start_mark
        )

    if node.tag in ("!env", "!env:file"):
        try:
            value = os.environ[value]
        except KeyError:
            raise ConstructorError(
                None,
                None,
                f"Environment variable {value} is not set",
                node.start_mark,
            ) from None

    if node.tag == "!env":
        return value

    try:
        return Path(value).expanduser().read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError) as error:
        raise ConstructorError(
            None, None, f"Cannot read {value}: {error}", node.start_mark
        ) from error


CustomTagLoader.add_constructor("!env", _construct)
CustomTagLoader.add_constructor("!env:file", _construct)
CustomTagLoader.add_constructor("!file", _construct)
