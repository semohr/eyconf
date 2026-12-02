from __future__ import annotations
from dataclasses import dataclass, field
import os
from pathlib import Path

import pytest
import yaml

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

    def test_environment_interpolation_can_be_disabled(
        self, tmp_config_path, monkeypatch
    ):
        monkeypatch.delenv("MISSING_CONFIG_TEXT", raising=False)
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${MISSING_CONFIG_TEXT} $$"\n'
        )

        conf = EYConf(Config42, enable_env_replace=False)
        assert conf._data.str_field == "${MISSING_CONFIG_TEXT} $$"

        tmp_config_path.write_text('int_field: 42\nstr_field: "$${CONFIG_TEXT}"\n')
        conf.reload()
        assert conf._data.str_field == "$${CONFIG_TEXT}"

    @pytest.mark.parametrize(
        "enable_env_replace", [True, False], ids=["enabled", "disabled"]
    )
    def test_env_tag(self, tmp_config_path, monkeypatch, enable_env_replace):
        monkeypatch.setenv("CONFIG_TEXT", "from env")
        tmp_config_path.write_text("int_field: 42\nstr_field: !env CONFIG_TEXT\n")

        conf = EYConf(Config42, enable_env_replace=enable_env_replace)
        assert conf._data.str_field == "from env"

    def test_custom_tags_can_be_disabled(self, tmp_config_path, monkeypatch):
        monkeypatch.setenv("CONFIG_TEXT", "from env")
        tmp_config_path.write_text("int_field: 42\nstr_field: !env CONFIG_TEXT\n")

        with pytest.raises(yaml.YAMLError):
            EYConf(Config42, enable_custom_tags=False)

    def test_plain_yaml_loads_when_custom_tags_are_disabled(self, tmp_config_path):
        tmp_config_path.write_text("int_field: 7\nstr_field: plain\n")

        conf = EYConf(Config42, enable_custom_tags=False)
        assert conf._data.int_field == 7
        assert conf._data.str_field == "plain"

    def test_missing_env_tag_fails_clearly(self, tmp_config_path, monkeypatch):
        monkeypatch.delenv("MISSING_TAG", raising=False)
        tmp_config_path.write_text("int_field: 42\nstr_field: !env MISSING_TAG\n")

        with pytest.raises(
            yaml.YAMLError, match="Environment variable MISSING_TAG is not set"
        ):
            EYConf(Config42)

    def test_env_file_tag(self, tmp_config_path, monkeypatch, tmp_path):
        secret = tmp_path / "secret"
        secret.write_text("secret value\n")
        monkeypatch.setenv("CONFIG_SECRET_FILE", str(secret))
        tmp_config_path.write_text(
            "int_field: 42\nstr_field: !env:file CONFIG_SECRET_FILE\n"
        )

        assert EYConf(Config42)._data.str_field == "secret value"

    def test_file_tag_multiline(self, tmp_config_path, tmp_path):
        message = tmp_path / "message.txt"
        message.write_text("line one\nline two\n")
        tmp_config_path.write_text(f"int_field: 42\nstr_field: !file {message}\n")

        assert EYConf(Config42)._data.str_field == "line one\nline two"

    @pytest.mark.parametrize(
        ("env_value", "placeholder", "expected"),
        [
            (None, "${CONFIG_TEXT:-fallback}", "fallback"),
            ("", "${CONFIG_TEXT:-fallback}", "fallback"),
            ("", "${CONFIG_TEXT}", ""),
            ("present", "${CONFIG_TEXT:-fallback}", "present"),
        ],
        ids=("unset-default", "empty-default", "empty-value", "set-value"),
    )
    def test_environment_fallbacks_and_empty_values(
        self, tmp_config_path, monkeypatch, env_value, placeholder, expected
    ):
        if env_value is None:
            monkeypatch.delenv("CONFIG_TEXT", raising=False)
        else:
            monkeypatch.setenv("CONFIG_TEXT", env_value)

        tmp_config_path.write_text(f'int_field: 42\nstr_field: "{placeholder}"\n')
        assert EYConf(Config42)._data.str_field == expected

    @pytest.mark.parametrize(
        ("yaml_line", "variable"),
        [
            ('str_field: "${MISSING_CONFIG_TEXT}"', "MISSING_CONFIG_TEXT"),
            ("str_field: value # ${MISSING_COMMENT_VALUE}", "MISSING_COMMENT_VALUE"),
        ],
        ids=("value", "comment"),
    )
    def test_unset_environment_variable_fails_clearly(
        self, tmp_config_path, monkeypatch, yaml_line, variable
    ):
        monkeypatch.delenv(variable, raising=False)
        tmp_config_path.write_text(f"int_field: 42\n{yaml_line}\n")
        with pytest.raises(
            ValueError, match=f"Environment variable {variable} is not set"
        ):
            EYConf(Config42)

    @pytest.mark.parametrize(
        ("variable", "file_contents", "expected"),
        [
            ("CONFIG_SECRET_FILE", "  secret value  \r\n\n", "secret value"),
            ("config_secret_file", "secret value\n", "secret value"),
            ("CONFIG_SECRET_FILE", "${OTHER_TEXT}\n", "${OTHER_TEXT}"),
        ],
        ids=("trim-whitespace", "lowercase-name", "no-recursive-expansion"),
    )
    def test_file_backed_environment_value(
        self, tmp_config_path, monkeypatch, tmp_path, variable, file_contents, expected
    ):
        secret_file = tmp_path / "secret"
        secret_file.write_text(file_contents)
        monkeypatch.setenv(variable, str(secret_file))
        monkeypatch.setenv("OTHER_TEXT", "expanded")
        placeholder = "${" + variable + "}"
        tmp_config_path.write_text(f'int_field: 42\nstr_field: "{placeholder}"\n')
        assert EYConf(Config42)._data.str_field == expected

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

    @pytest.mark.parametrize(
        "file_contents",
        [None, b"\xff"],
        ids=("missing-file", "invalid-encoding"),
    )
    def test_file_backed_read_errors(
        self, tmp_config_path, monkeypatch, tmp_path, file_contents
    ):
        secret_file = tmp_path / "secret"
        if file_contents is not None:
            secret_file.write_bytes(file_contents)
        monkeypatch.setenv("CONFIG_SECRET_FILE", str(secret_file))
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${CONFIG_SECRET_FILE}"\n'
        )

        with pytest.raises(
            ValueError,
            match="Unable to read file for environment variable CONFIG_SECRET_FILE",
        ) as error:
            EYConf(Config42)
        assert str(secret_file) not in str(error.value)

    def test_unset_file_variable_fails_clearly(self, tmp_config_path, monkeypatch):
        monkeypatch.delenv("MISSING_SECRET_FILE", raising=False)
        tmp_config_path.write_text(
            'int_field: 42\nstr_field: "${MISSING_SECRET_FILE}"\n'
        )
        with pytest.raises(ValueError, match="MISSING_SECRET_FILE is not set"):
            EYConf(Config42)

    def test_environment_interpolation_is_not_recursive(
        self, tmp_config_path, monkeypatch
    ):
        monkeypatch.setenv("CONFIG_TEXT", "${OTHER_TEXT}")
        monkeypatch.setenv("OTHER_TEXT", "expanded")
        tmp_config_path.write_text('int_field: 42\nstr_field: "${CONFIG_TEXT}"\n')
        assert EYConf(Config42)._data.str_field == "${OTHER_TEXT}"

    @pytest.mark.parametrize(
        ("expression", "expected"),
        [
            ("$$", "$"),
            ("$${CONFIG_TEXT}", "${CONFIG_TEXT}"),
            ("$$${CONFIG_TEXT}", "$expanded"),
        ],
        ids=(
            "escaped-dollar",
            "escaped-placeholder",
            "escaped-dollar-before-placeholder",
        ),
    )
    def test_dollar_escaping(self, tmp_config_path, monkeypatch, expression, expected):
        monkeypatch.setenv("CONFIG_TEXT", "expanded")
        tmp_config_path.write_text(f'int_field: 42\nstr_field: "{expression}"\n')
        assert EYConf(Config42)._data.str_field == expected

    def test_interpolation_in_nested_yaml(self, tmp_config_path, monkeypatch):
        monkeypatch.setenv("NESTED_VALUE", "interpolated")
        tmp_config_path.write_text('nested:\n  value: "${NESTED_VALUE}"\n')
        conf = EYConf(ConfigWithNestedValue)
        assert conf._data.nested.value == "interpolated"
