from __future__ import annotations
from dataclasses import dataclass, field
import os
from pathlib import Path

import pytest

from eyconf import EYConf


@pytest.fixture(autouse=True)
def tmp_config_path(tmp_path) -> Path:
    config_file_path = tmp_path / "config.yml"
    os.environ["EYCONF_CONFIG_FILE"] = str(config_file_path)
    return config_file_path


@dataclass
class Config42:
    int_field: int = 42
    str_field: str = field(default="FortyTwo!")


@dataclass
class NestedConfig:
    value: str = "default"


@dataclass
class ConfigWithNestedValue:
    nested: NestedConfig = field(default_factory=NestedConfig)


class TestEYConfFile:
    """Tests the default EYConf configuration file handling."""

    def test_init(self, tmp_config_path):
        conf = EYConf(Config42)
        assert isinstance(conf, EYConf)
        assert conf._schema == Config42

        with pytest.raises(ValueError):
            EYConf("not a dataclass")  # type: ignore

    def test_init_bad_defaults(self):
        # Schema with bad defaults
        with pytest.raises(TypeError):

            @dataclass
            class BadConfig:
                foo: Config42

            EYConf(BadConfig)

    def test_write_default(self, tmp_config_path, caplog):
        conf = EYConf(Config42)

        assert conf.path == tmp_config_path
        assert conf.path.exists()
        assert conf.path.read_text() == "int_field: 42\nstr_field: FortyTwo!\n"

        # Overwrite again
        with caplog.at_level("WARNING"):
            conf._write_default()
            assert "overwriting" in caplog.text.lower()

    def test_load_existing(self, tmp_config_path):
        with open(tmp_config_path, "w") as f:
            f.write("int_field: 20\nstr_field: Another value!\n")
        conf = EYConf(Config42)
        assert conf._data.int_field == 20
        assert conf._data.str_field == "Another value!"

    def test_reload(self, tmp_config_path):
        with open(tmp_config_path, "w") as f:
            f.write("int_field: 10\nstr_field: Temp value!\n")
        conf = EYConf(Config42)
        assert conf._data.int_field == 10
        assert conf._data.str_field == "Temp value!"

        # Modify the config file
        with open(tmp_config_path, "w") as f:
            f.write("int_field: 99\nstr_field: Changed value!\n")

        conf.reload()
        assert conf._data.int_field == 99
        assert conf._data.str_field == "Changed value!"

        # Should raise for missing config
        tmp_config_path.unlink()
        with pytest.raises(FileNotFoundError):
            conf.reload()

    def test_reset(self, tmp_config_path):
        with open(tmp_config_path, "w") as f:
            f.write("int_field: 5\nstr_field: Old value!\n")
        conf = EYConf(Config42)
        assert conf._data.int_field == 5
        assert conf._data.str_field == "Old value!"

        conf.reset()
        assert conf._data.int_field == 42
        assert conf._data.str_field == "FortyTwo!"

    def test_repr(self, tmp_config_path):
        conf = EYConf(Config42)
        repr_str = repr(conf)
        assert "EYConf" in repr_str
        assert "int_field" in repr_str
        assert "str_field" in repr_str

    def test_default_validate(self, tmp_config_path):
        with open(tmp_config_path, "w") as f:
            f.write("int_field: 5\n")  # omit str_field to use default
        conf = EYConf(Config42)
        conf._data.str_field = "FortyTwo!"

    def test_environment_interpolation_and_reload(self, tmp_config_path, monkeypatch):
        monkeypatch.setenv("CONFIG_TEXT", "first")
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${CONFIG_TEXT}" # ${CONFIG_TEXT}\n'
        )
        conf = EYConf(Config42)
        assert conf._data.str_field == "first"

        monkeypatch.setenv("CONFIG_TEXT", "second")
        conf.reload()
        assert conf._data.str_field == "second"

    def test_environment_interpolation_can_be_disabled(self, tmp_config_path, monkeypatch):
        monkeypatch.delenv("MISSING_CONFIG_TEXT", raising=False)
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${MISSING_CONFIG_TEXT} $$"\n'
        )

        conf = EYConf(Config42, enable_env_replace=False)
        assert conf._data.str_field == "${MISSING_CONFIG_TEXT} $$"

        tmp_config_path.write_text('int_field: 42\nstr_field: "$${CONFIG_TEXT}"\n')
        conf.reload()
        assert conf._data.str_field == "$${CONFIG_TEXT}"

    def test_environment_fallbacks_and_empty_values(self, tmp_config_path, monkeypatch):
        monkeypatch.delenv("CONFIG_TEXT", raising=False)
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${CONFIG_TEXT:-fallback}"\n'
        )
        assert EYConf(Config42)._data.str_field == "fallback"

        monkeypatch.setenv("CONFIG_TEXT", "")
        assert EYConf(Config42)._data.str_field == "fallback"
        tmp_config_path.write_text('int_field: 42\nstr_field: "${CONFIG_TEXT}"\n')
        assert EYConf(Config42)._data.str_field == ""

        monkeypatch.setenv("CONFIG_TEXT", "present")
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${CONFIG_TEXT:-fallback}"\n'
        )
        assert EYConf(Config42)._data.str_field == "present"

    def test_unset_environment_variable_fails_clearly(self, tmp_config_path, monkeypatch):
        monkeypatch.delenv("MISSING_CONFIG_TEXT", raising=False)
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${MISSING_CONFIG_TEXT}"\n'
        )
        with pytest.raises(ValueError, match="Environment variable MISSING_CONFIG_TEXT is not set"):
            EYConf(Config42)

    def test_file_backed_environment_value(self, tmp_config_path, monkeypatch, tmp_path):
        secret_file = tmp_path / "secret"
        secret_file.write_text("  secret value  \r\n\n")
        monkeypatch.setenv("CONFIG_SECRET_FILE", str(secret_file))
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${CONFIG_SECRET_FILE}"\n'
        )
        assert EYConf(Config42)._data.str_field == "secret value"

        monkeypatch.setenv("OTHER_TEXT", "expanded")
        secret_file.write_text("${OTHER_TEXT}\n")
        assert EYConf(Config42)._data.str_field == "${OTHER_TEXT}"

        monkeypatch.setenv("config_secret_file", str(secret_file))
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${config_secret_file}"\n'
        )
        assert EYConf(Config42)._data.str_field == "${OTHER_TEXT}"

    def test_file_backed_fallback_empty_and_multiline(
        self, tmp_config_path, monkeypatch, tmp_path, caplog
    ):
        secret_file = tmp_path / "secret"
        monkeypatch.setenv("CONFIG_SECRET_FILE", "")
        secret_file.write_text("")
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${CONFIG_SECRET_FILE:-'
            + str(secret_file)
            + '}"\n'
        )
        with caplog.at_level("WARNING"):
            assert EYConf(Config42)._data.str_field == ""
        assert "is empty" in caplog.text

        secret_file.write_text("  secret contents\nsecond line  \n")
        assert EYConf(Config42)._data.str_field == "secret contents second line"

    def test_unset_file_variable_fails_clearly(self, tmp_config_path, monkeypatch):
        monkeypatch.delenv("MISSING_SECRET_FILE", raising=False)
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${MISSING_SECRET_FILE}"\n'
        )
        with pytest.raises(ValueError, match="MISSING_SECRET_FILE is not set"):
            EYConf(Config42)

    def test_interpolation_in_comments(self, tmp_config_path, monkeypatch):
        monkeypatch.delenv("MISSING_COMMENT_VALUE", raising=False)
        tmp_config_path.write_text(
            "int_field: 42\nstr_field: value # ${MISSING_COMMENT_VALUE}\n"
        )
        with pytest.raises(ValueError, match="MISSING_COMMENT_VALUE is not set"):
            EYConf(Config42)

    def test_environment_interpolation_is_not_recursive(self, tmp_config_path, monkeypatch):
        monkeypatch.setenv("CONFIG_TEXT", "${OTHER_TEXT}")
        monkeypatch.setenv("OTHER_TEXT", "expanded")
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${CONFIG_TEXT}"\n'
        )
        assert EYConf(Config42)._data.str_field == "${OTHER_TEXT}"

    def test_dollar_escaping(self, tmp_config_path, monkeypatch):
        monkeypatch.setenv("CONFIG_TEXT", "expanded")

        tmp_config_path.write_text('int_field: 42\nstr_field: "$$"\n')
        assert EYConf(Config42)._data.str_field == "$"

        tmp_config_path.write_text('int_field: 42\nstr_field: "$${CONFIG_TEXT}"\n')
        assert EYConf(Config42)._data.str_field == "${CONFIG_TEXT}"

        tmp_config_path.write_text('int_field: 42\nstr_field: "$$${CONFIG_TEXT}"\n')
        assert EYConf(Config42)._data.str_field == "$expanded"

    def test_interpolation_in_nested_yaml(self, tmp_config_path, monkeypatch):
        monkeypatch.setenv("NESTED_VALUE", "interpolated")
        tmp_config_path.write_text('nested:\n  value: "${NESTED_VALUE}"\n')
        conf = EYConf(ConfigWithNestedValue)
        assert conf._data.nested.value == "interpolated"
