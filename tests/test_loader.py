from __future__ import annotations

import pytest
import yaml
from yaml.constructor import ConstructorError

from eyconf.loader import CustomTagLoader


def load(text: str):
    return yaml.load(text, Loader=CustomTagLoader)


def test_env_tag(monkeypatch):
    monkeypatch.setenv("APP_NAME", "eyconf")

    assert load("name: !env APP_NAME\n") == {"name": "eyconf"}


def test_file_tags(monkeypatch, tmp_path):
    (tmp_path / "secret").write_text("s3cret\n")
    monkeypatch.setenv("TOKEN_FILE", str(tmp_path / "secret"))
    monkeypatch.chdir(tmp_path)

    assert load("token: !env:file TOKEN_FILE\ncertificate: !file ./secret\n") == {
        "token": "s3cret",
        "certificate": "s3cret",
    }


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("name: !env MISSING\n", "Environment variable MISSING is not set"),
        ("token: !env:file MISSING\n", "Environment variable MISSING is not set"),
    ],
    ids=["env", "env-file"],
)
def test_missing_variable(monkeypatch, text, message):
    monkeypatch.delenv("MISSING", raising=False)

    with pytest.raises(ConstructorError, match=message):
        load(text)


@pytest.mark.parametrize(
    "text",
    ["token: !env:file TOKEN_FILE\n", "certificate: !file missing.pem\n"],
    ids=["env-file", "file"],
)
def test_missing_file(monkeypatch, tmp_path, text):
    monkeypatch.setenv("TOKEN_FILE", str(tmp_path / "missing"))
    monkeypatch.chdir(tmp_path)

    with pytest.raises(ConstructorError, match="Cannot read"):
        load(text)


@pytest.mark.parametrize(
    "text",
    [
        "value: !include other.yaml\n",
        "value: !!python/object/apply:os.system ['echo unsafe']\n",
    ],
    ids=["include", "python"],
)
def test_unsupported_tags(text):
    with pytest.raises(yaml.YAMLError):
        load(text)
