import argparse
import io
import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import Field, dataclass, field, fields, is_dataclass
from enum import Enum, auto
from pathlib import Path
from typing import ClassVar, Literal, Protocol, TypeGuard, cast


class OptionsException(Exception):
    pass


class TimMode(Enum):
    """
    Controls Tim Murphy's level of unsolicited commentary.

    VANILLA:
        Tim behaves as originally intended.

    OFF:
        Tim has been temporarily relieved of his duties.

    UNHINGED:
        Tim has abandoned reason, restraint, and all concern
        for the welfare of local Gallimimus populations.
    """

    VANILLA = auto()
    OFF = auto()
    UNHINGED = auto()


class OptionDataclassType(Protocol):
    """
    Protocol for typehinting options dataclasses
    """

    __dataclass_fields__: ClassVar[dict[str, Field[object]]]
    group_title: ClassVar[str]

    def validate(self) -> bool: ...


def _is_option_dataclass(val: object) -> TypeGuard[OptionDataclassType]:
    return is_dataclass(val) and not isinstance(val, type) and hasattr(val, "validate")


def _get_help_text(f: Field[object]) -> str:
    metadata = cast(Mapping[str, object], f.metadata)
    raw_help = metadata.get("help", "")
    return raw_help if isinstance(raw_help, str) else ""


def _get_int_meta(f: Field[object], key: str) -> int | None:
    metadata = cast(Mapping[str, object], f.metadata)
    val = metadata.get(key)
    return val if isinstance(val, int) and not isinstance(val, bool) else None


def _get_field_value(obj: OptionDataclassType, field_name: str) -> object:
    return cast(object, getattr(obj, field_name))


@dataclass(frozen=True)
class OptionFieldSpec:
    """
    Strictly typed metadata describing a single leaf option field.
    """

    target: OptionDataclassType
    name: str
    cli_name: str
    group: str
    group_title: str
    kind: Literal["bool", "int", "enum"]
    default: bool | int | Enum
    help_text: str = ""
    min_val: int | None = None
    max_val: int | None = None
    enum_type: type[Enum] | None = None

    def get_value(self) -> bool | int | Enum:
        raw = cast(object, getattr(self.target, self.name))
        if isinstance(raw, (bool, int, Enum)):
            return raw
        raise OptionsException(f"Unexpected value type for {self.name}: {type(raw).__name__}")

    def set_value(self, value: bool | int | Enum) -> None:
        setattr(self.target, self.name, value)


def iter_option_fields(obj: OptionDataclassType) -> Iterator[OptionFieldSpec]:
    """
    Recursively yield strictly typed descriptors for every leaf option
    across `obj` and any nested OptionDataclassType subgroups.
    """
    group_name = type(obj).__name__
    group_title = obj.group_title

    for f in fields(obj):
        field_type = cast(object, f.type)
        current_val = _get_field_value(obj, f.name)

        if _is_option_dataclass(current_val):
            yield from iter_option_fields(current_val)
            continue

        help_text = _get_help_text(f)
        cli_name = f.name.replace("_", "-")

        if field_type is bool and isinstance(current_val, bool):
            yield OptionFieldSpec(
                target=obj,
                name=f.name,
                cli_name=cli_name,
                group=group_name,
                group_title=group_title,
                kind="bool",
                default=current_val,
                help_text=help_text,
            )
        elif field_type is int and isinstance(current_val, int) and not isinstance(current_val, bool):
            yield OptionFieldSpec(
                target=obj,
                name=f.name,
                cli_name=cli_name,
                group=group_name,
                group_title=group_title,
                kind="int",
                default=current_val,
                help_text=help_text,
                min_val=_get_int_meta(f, "min"),
                max_val=_get_int_meta(f, "max"),
            )
        elif isinstance(field_type, type) and issubclass(field_type, Enum) and isinstance(current_val, Enum):
            yield OptionFieldSpec(
                target=obj,
                name=f.name,
                cli_name=cli_name,
                group=group_name,
                group_title=group_title,
                kind="enum",
                default=current_val,
                help_text=help_text,
                enum_type=field_type,
            )
        else:
            raise OptionsException(f"Invalid or unsupported field type for {f.name}: {field_type}")


def _validate_option_bounds(obj: OptionDataclassType) -> bool:
    """
    Validate all integer option fields against their declared `min` and `max` metadata.
    """
    for spec in iter_option_fields(obj):
        if spec.kind != "int":
            continue

        val = _get_field_value(spec.target, spec.name)
        if not isinstance(val, int) or isinstance(val, bool):
            raise OptionsException(f"Expected int for {spec.name} but got {type(val).__name__}")

        if (spec.min_val is not None and val < spec.min_val) or (spec.max_val is not None and val > spec.max_val):
            low = spec.min_val if spec.min_val is not None else "-inf"
            high = spec.max_val if spec.max_val is not None else "inf"
            raise OptionsException(f"Invalid value for {spec.name} ({val}). Valid values: [{low} - {high}]")

    return True


@dataclass
class QoLFlags:
    """
    Quality of life options
    """

    group_title: ClassVar[str] = "Quality of Life Options"

    passive_health_regen: bool = field(default=False, metadata={"help": "Enable slow, passive health regen"})
    infinite_lives: bool = field(default=False, metadata={"help": "Grant infinite lives, no game overs"})
    infinite_cattle_prod: bool = field(default=False, metadata={"help": "Cattle prod battery never runs out"})
    infinite_ammo: bool = field(default=False, metadata={"help": "Primary and secondary weapons never run out of ammo"})
    linked_gates: bool = field(default=False, metadata={"help": "Opening one overworld gate opens them all"})
    warp_home: bool = field(
        default=False,
        metadata={"help": "Hold start and press select to warp back to the start or the building entrance when inside"},
    )

    def validate(self) -> bool:
        return _validate_option_bounds(self)


@dataclass
class JPFlags:
    """
    General options

    NOTE: All option (field) names must be unique across all subgroups
    """

    group_title: ClassVar[str] = "General Options"

    eggs_required: int = field(
        default=18,
        metadata={"help": "Number of raptor eggs required to beat the game", "min": 0, "max": 18},
    )
    entrance_rando: bool = field(default=False, metadata={"help": "Apply overworld entrance randomization"})
    multiworld: bool = field(default=False, metadata={"help": "Apply Archipelago multiworld patches"})
    qol_flags: QoLFlags = field(default_factory=QoLFlags)

    def validate(self) -> bool:
        """
        Validate user settings.
        """
        return _validate_option_bounds(self)


@dataclass
class CLIArgs:
    """
    Container for top-level CLI arguments outside JPFlags.
    """

    input_file: str | None = None
    output_file: str | None = None
    settings_file: str | None = None
    seed: str | None = None


def get_arg_parser() -> argparse.ArgumentParser:
    """
    Get an arg parse instance for the rando.
    """
    parser = argparse.ArgumentParser(description="Jurassic Park (SNES) Randomizer")

    # Start with the options that aren't part of the JPFlags object
    _ = parser.add_argument(
        "--input-file", help="Path for the vanilla input ROM file", type=str, default=argparse.SUPPRESS
    )
    _ = parser.add_argument(
        "--output-file", help="Path for the modified output ROM file", type=str, default=argparse.SUPPRESS
    )
    _ = parser.add_argument(
        "--settings-file", help="Path for a TOML settings file", type=str, default=argparse.SUPPRESS
    )
    _ = parser.add_argument("--seed", help="RNG seed value", type=str, default=argparse.SUPPRESS)

    for spec in iter_option_fields(JPFlags()):
        if spec.kind == "int":
            _ = parser.add_argument(f"--{spec.cli_name}", help=spec.help_text, type=int, default=argparse.SUPPRESS)
        elif spec.kind == "bool":
            _ = parser.add_argument(
                f"--{spec.cli_name}", help=spec.help_text, action=argparse.BooleanOptionalAction, default=None
            )
        elif spec.kind == "enum" and spec.enum_type is not None:
            _ = parser.add_argument(
                f"--{spec.cli_name}",
                help=spec.help_text,
                default=argparse.SUPPRESS,
                choices=[e.name.lower() for e in spec.enum_type],
            )

    return parser


def _extract_args(obj: OptionDataclassType, settings: Mapping[str, object]) -> bool:
    """
    Loop over option fields and extract the argument/setting data from
    the settings dictionary onto each target dataclass instance.
    """
    for spec in iter_option_fields(obj):
        if spec.name not in settings:
            continue

        value = settings[spec.name]

        if spec.kind == "bool":
            if value is None:
                continue
            if not isinstance(value, bool):
                raise OptionsException(f"Expected bool for {spec.name} but got {type(value).__name__}")
            setattr(spec.target, spec.name, value)

        elif spec.kind == "int":
            # Explicitly exclude bools since they are a subclass of int
            if not isinstance(value, int) or isinstance(value, bool):
                raise OptionsException(f"Expected int for {spec.name} but got {type(value).__name__}")
            setattr(spec.target, spec.name, value)

        elif spec.kind == "enum" and spec.enum_type is not None:
            if not isinstance(value, str):
                raise OptionsException(f"Expected str for enum {spec.name} but got {type(value).__name__}")
            try:
                setattr(spec.target, spec.name, spec.enum_type[value.upper()])
            except KeyError as e:
                raise OptionsException(f"Invalid enum value for {spec.name}: {value}") from e

    return obj.validate()


def _get_option_names(obj: OptionDataclassType) -> set[str]:
    """
    Get a set containing all option names. This is used to detect
    invalid fields in the input settings.
    """
    return {spec.name for spec in iter_option_fields(obj)}


def _validate_settings(obj: OptionDataclassType, settings: Mapping[str, object]) -> None:
    valid_names = _get_option_names(obj)

    # These are not part of the dataclasses, but are valid
    # options for the rando
    valid_names.update(["input_file", "output_file", "settings_file", "seed"])

    for name in settings:
        if name not in valid_names:
            raise OptionsException(f"Unknown option: {name}")


def to_flag_data(args: argparse.Namespace, flags: JPFlags) -> CLIArgs:
    """
    Build a JPFlags object and typed CLIArgs from an argparse namespace.

    Order of argument precedence is:
        - Command line
        - Settings file
        - Defaults
    """
    arg_vars = cast(Mapping[str, object], vars(args))

    settings_file = arg_vars.get("settings_file")
    if isinstance(settings_file, str):
        parse_settings_file(settings_file, flags)

    _ = _extract_args(flags, arg_vars)
    _validate_settings(flags, arg_vars)

    input_file = arg_vars.get("input_file")
    output_file = arg_vars.get("output_file")
    seed = arg_vars.get("seed")

    return CLIArgs(
        input_file=input_file if isinstance(input_file, str) else None,
        output_file=output_file if isinstance(output_file, str) else None,
        settings_file=settings_file if isinstance(settings_file, str) else None,
        seed=seed if isinstance(seed, str) else None,
    )


def parse_settings_file(file_path: str | Path, flags: JPFlags) -> None:
    """
    Parse a settings file into JP flags.

    Settings files use TOML format to specify game arguments.

    NOTE: TOML fields are intentionally flattened for simplicity.  This means
          that sub-objects in the flags can't re-use names. This is worth it
          so that user's don't have to worry about toml sub-sections.
    """
    with open(file_path, encoding="utf-8") as file:
        buffer = io.StringIO(file.read())
        parse_settings_file_data(buffer, flags)


def parse_settings_file_data(file_data: io.StringIO, flags: JPFlags) -> None:
    """
    Parse data from a settings file into JPFlags

    Settings are specified in TOML format, stored in a StringIO.
    """
    settings = cast(Mapping[str, object], tomllib.loads(file_data.getvalue()))
    _ = _extract_args(flags, settings)
    _validate_settings(flags, settings)


def parse_cli_args(argv: list[str] | None = None) -> tuple[CLIArgs, JPFlags]:
    """
    Recommended entry point for callers: parses CLI arguments and returns
    strictly typed CLIArgs and JPFlags objects without exposing argparse.Namespace.
    """
    parser = get_arg_parser()
    namespace = parser.parse_args(argv)
    flags = JPFlags()
    cli_args = to_flag_data(namespace, flags)
    return cli_args, flags


def create_default_settings_file(output_path: str | Path = "./settings.toml") -> None:
    """
    Helper utility to generate a default toml settings file from the rando options.
    """
    buffer = io.StringIO()

    for spec in iter_option_fields(JPFlags()):
        _ = buffer.write(f"# {spec.help_text}\n")
        if spec.kind == "int":
            _ = buffer.write(f"{spec.name} = {spec.default}\n\n")
        elif spec.kind == "bool" and isinstance(spec.default, bool):
            _ = buffer.write(f"{spec.name} = {str(spec.default).lower()}\n\n")
        elif spec.kind == "enum" and isinstance(spec.default, Enum):
            _ = buffer.write(f'{spec.name} = "{spec.default.name.lower()}"\n\n')

    with open(output_path, "w", encoding="utf-8") as file:
        _ = file.write(buffer.getvalue())


def main() -> None:
    """
    Small helper main.  Eventually this could move into a tool or utility
    outside of this file.
    """
    create_default_settings_file()


if __name__ == "__main__":
    main()
