# Advanced Usage

EYConf provides several advanced features to customize its behavior and integrate seamlessly into your projects.

## Change Configuration File Path

To change the path of the configuration file, you can set the `EYCONF_CONFIG_FILE` environment variable to the desired path before creating the {py:class}`~eyconf.config.EYConf` instance:

```bash
export EYCONF_CONFIG_FILE="/path/to/your/config.yaml"
```

Alternatively, you can pass override the {py:meth}`~eyconf.config.EYConf.get_file` method in a subclass of {py:class}`~eyconf.config.EYConf`. We recommend this approach if you want to have more control over the configuration file location, this also allows you to add helper methods specific to your application configuration.

```python
from eyconf import EYConf
class CustomConfig(EYConf):
    @staticmethod
    def get_file() -> Path:
        return Path("/path/to/your/config.yaml").expanduser().resolve()
config = CustomConfig(ConfigSchema)
```

{ref}`Why can I not just provide a path to the constructor? <faq:why-can-i-not-just-provide-a-path-to-the-constructor>`

## Environment Variables in YAML

EYConf interpolates supported environment-variable placeholders in the raw YAML text before parsing it.
The syntax is _loosely_ inspired by docker compose.

```yaml
host: ${APP_HOST}
port: ${APP_PORT:-8080}
password: ${APP_PASSWORD_FILE:-/run/secrets/password}
```

- `${VAR}` requires `VAR` to be set; an empty value is allowed, but raises if `VAR` is not set.
- `${VAR:-default}` uses the default when `VAR` is unset or empty.
- `$$` produces a literal `$`; in particular, `$${VAR}` would produce the literal text `${VAR}` without interpolating it.
- A variable ending in `_FILE` is treated as a path, and the file's text is substituted. Leading and trailing whitespace is stripped.

> [!Note]
> It is **your responsibility** to make sure the substituted text is valid in its YAML context.
>
> This env var substitution is based on simple regex.
> Consequently, interpolation also applies e.g. inside comments.
> Substituted values are not escaped or quoted for YAML, and placeholders inside environment values, defaults, or file contents are not interpolated recursively.

To disable environment interpolation, you can pass `enable_env_replace=False` to `EYConf`:

```python
config = EYConf(ConfigSchema, enable_env_replace=False)
```

## YAML Tags

We use a custom yaml loader which also supports custom tags.
You can use them as an alternative to the regex-based environment interpolation above.
The advantage of using tags is that they work with schema validation, e.g. as live previews in some editors like [VS Code](https://github.com/redhat-developer/vscode-yaml/blob/main/README.md#associating-schemas).

The following tags are supported:

```yaml
api_key: !env API_KEY
token: !env:file API_TOKEN_FILE
certificate: !file /path/to/cert.pem
```

- `!env API_KEY` returns the environment variable `API_KEY` as a string.
- `!env:file API_TOKEN_FILE` reads the path stored in `API_TOKEN_FILE` and returns the contents of that file as a string.
- `!file /path/to/cert.pem` reads the content directly from the specified file.

`!env` does not apply the `_FILE` suffix rule. A variable named `TOKEN_FILE` returns its value as-is; use `!env:file TOKEN_FILE` to read the file it points to.

> [!Note]
> Paths expand `~` and resolve against the current working directory. Files are read as
> UTF-8 and stripped of surrounding whitespace. A missing variable or unreadable file
> raises a `yaml.constructor.ConstructorError` with the source location.

To disable custom tag support, you can pass `enable_custom_tags=False` to `EYConf`:

```python
config = EYConf(ConfigSchema, enable_custom_tags=False)
```

## YAML Schema Validation

Editors can validate a YAML file as you edit it using a JSON Schema.
This is not a feature of EYConf, but it's a trick worth knowing.

The example schema below is hosted in the EYConf repository at
[`docs/examples/app-config.schema.json`](https://raw.githubusercontent.com/semohr/eyconf/main/docs/examples/app-config.schema.json),
so it is reachable by the editor over the internet.
This schema requires a `host`, a `port` between 1 and 65535, and an
`api_key` string, and rejects unknown properties:

```json
{
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "EYConf application configuration",
    "type": "object",
    "properties": {
        "host": { "type": "string" },
        "port": { "type": "integer", "minimum": 1, "maximum": 65535 },
        "api_key": { "type": "string" }
    },
    "required": ["host", "port", "api_key"],
    "additionalProperties": false
}
```

To use it with the [VS Code YAML extension](https://marketplace.visualstudio.com/items?itemName=redhat.vscode-yaml),
simply add a schema directive at the top of your YAML file.
The YAML file is then checked against the remote schema while you edit it:

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/semohr/eyconf/main/docs/examples/app-config.schema.json
host: api.example.com
port: 8443
api_key: !env API_KEY
```

The editor reports errors such as a missing required property, an invalid port,
or an unrecognized key. The same YAML can still be loaded and validated at
runtime by EYConf — editor validation is an additional early feedback loop.

If you want to allow the use of the EYConf's custom tags (as outlined in the previous section)
you need to add them in extension settings:

```json
{
    "yaml.customTags": ["!env scalar", "!env:file scalar", "!file scalar"]
}
```

## Without YAML File / Memory Only Validation

Sometimes you might want to create a configuration without creating or loading a YAML file. This is possible by using
the {py:class}`~eyconf.config.Config` base class. We still expect you to provide a schema using dataclasses.

```python
from eyconf import Config


@dataclass
class Transport:
    """Email transport configuration"""
    host: str = 'imap.example.com'
    port: int = 993
    username: str = 'user'
    password: str = 'password'
    use_ssl: bool = False

@dataclass
class ConfigSchema:
    """My configuration schema

    Docstrings are used as comments in the generated yaml file!
    """
    transport: Transport

# Loaded from memory only
data = {
    "transport": {
        "host": "custom.example.com",
        "port": 993,
        "username": "custom_user",
        "password": "custom_password",
        "use_ssl": True,
    },
}
config = Config(data=data, schema=ConfigSchema)
```

## Dict style access

While we do not recommend using dict style access to configuration values, as you lose type safety and autocompletion, it is still possible to access configuration values using dict style access if you
really need or want to.

A common usecase is to work around reserved keywords in Python. The yaml you need to work with might contain reserved `import` or `class`.

To do so you can either use our utility decorator `@dict_access` or create a `__getitem__` method in your dataclass to convert your dataclass schema into a dictionary-like object:

```python
from eyconf.utils import dict_access

@dict_access
@dataclass
class ConfigSchema:
    fortytwo: int = 42

```

This now allows you to access configuration values using dict style access:

```python
from eyconf import EYConf
from eyconf.utils import DictAccess
config = EYConf(ConfigSchema)

assert isinstance(config.data, DictAccess)
print(config.data["fortytwo"])  # Outputs: 42
```

:::{admonition} Warning
If you are using nested dataclasses in your configuration schema, make sure to apply the `@dict_access` decorator to all nested dataclasses as well. Otherwise, dict style access will not work for the nested dataclasses.
:::

To work around reserved keywords when using an existing yaml, you can use an alias in your dataclass:

```python
from dataclasses import dataclass, field

@dataclass
class ConfigSchema:
    import_: str = field(metadata={"alias": "import"})
```

This will use "import" on the yaml side, for validation, and dict-style access, but you can use `import_` for attribute-style access.

## Typer integration

The `eyconf.cli` module provides a convenient way to create a command-line interface (CLI) for managing configuration files using the [typer library](https://typer.tiangolo.com/). This can be particularly useful when you want to provide users with the ability to interact and modify configuration files via the terminal.

You need to install the `cli` additions to use this feature. You can install it using pip:

```bash
pip install eyconf[cli]
```

### Integrating the CLI into Your Project

To integrate the CLI into your project, follow these steps:

```python
from eyconf.cli import create_config_cli
from eyconf import EYConf
from your_project.config import ConfigSchema, Config  # Adjust the imports
from your_project import app  # Adjust the import to your actual Typer app

# Your main typer app
app = typer.Typer()
sub_app = create_config_cli(Config, ConfigSchema)
app.add_typer(sub_app, name="config")
```

### The CLI Commands

The CLI provides several commands to manage your configuration:

<div class="only-light">

```{typer} example:app.config
---
prog: config
theme: night_owlish
width: 80
---
```

</div>

<div class="only-dark">

```{typer} example:app.config
---
prog: config
theme: dimmed_monokai
width: 80
---
```

</div>

## Annotated Docstrings

You can use `Annotated` from the `typing` module to add docstrings to individual fields in your dataclasses. These docstrings will be included as comments in the generated YAML configuration file.

```python
from dataclasses import dataclass
from typing import Annotated

@dataclass
class ConfigSchema:
    """This is a config docstring."""
    host: Annotated[str, "The host of the server"] = "localhost"
    port: Annotated[int, "The port of the server"] = 8080
    use_ssl: Annotated[bool, "Whether to use SSL", "default: false"] = False
```

When you generate the YAML file using `EYConf`, the docstrings will appear as comments:

```yaml
# This is a config docstring.

# The host of the server
host: localhost
# The port of the server
port: 8080
# Whether to use SSL
# default: false
use_ssl: false
```

## Additional Fields

Sometimes you might want to validate only part of a schema, e.g. when building on existing yaml or a third-party tool.

For that, we provide the `@allow_additional` decorator, which can be used to mark dataclasses as allowing additional fields not defined in the schema. This is only applicable during validation.

```python
from dataclasses import dataclass
from eyconf.decorators import allow_additional

@allow_additional
@dataclass
class ConfigSchema:
    known_field: int = 42

config = EYConf(ConfigSchema)
```

We can now edit the config yaml file to include additional fields:

```yaml
# config.yaml
known_field: 42
extra_field: "this is new"
```

and wont receive a validation error:

```python
config.reload()  # Load file and validate, will not raise
```

:::{warning}
Using the `@allow_additional` decorator does not make the additional fields accessible!
If you want to access them, use the `ConfigExtra` class instead.
:::

If you want to allow additional fields, access and set them, you can use the `ConfigExtra` class:

```python
from dataclasses import dataclass
from eyconf.config import ConfigExtra

@dataclass
class ConfigSchema:
    known_field: int = 42

config = ConfigExtra(ConfigSchema())
config.data.extra_field = 43
config.data["extra_field_2"] = 44 # also enables dict style access

print(config.schema_data) # {'known_field': 42}
print(config.extra_data)  # {'extra_field': 43, 'extra_field_2': 44}
```
