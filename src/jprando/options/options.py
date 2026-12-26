import argparse
import io
import tomllib
from collections.abc import Mapping
from dataclasses import Field, dataclass, field, fields, is_dataclass
from enum import Enum, auto
from pathlib import Path
from typing import ClassVar, Protocol, TypeGuard, cast

# Type Checking Note:
# Because this class dynamically builds options from dataclasses, there are a number of
# cases where the static type checker reports things like Any as a return type.  These
# are being suppressed for now.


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


@dataclass
class QoLFlags:
    """
    Quality of life options
    """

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
        # All bools, nothing to validate
        return True


@dataclass
class JPFlags:
    """
    Collection of flags/settings for JPRando

    NOTE: All option (field) names must be unique across all subgroups
    """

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
        # The only setting that actually need validation is the egg count.
        # TODO: Switch this to use the field metadata
        if self.eggs_required < 0 or self.eggs_required > 18:
            raise OptionsException(f"Invalid egg count ({self.eggs_required}). Valid values: [0 - 18]")
        return True


@dataclass
class CLIArgs:
    """
    Container for top-level CLI arguments outside JPFlags.
    """

    input_file: str | None = None
    output_file: str | None = None
    settings_file: str | None = None
    seed: str | None = None


class OptionDataclassType(Protocol):
    """
    Protocol for typehinting options dataclasses
    """

    __dataclass_fields__: ClassVar[dict[str, Field[object]]]

    def validate(self) -> bool: ...


def _is_option_dataclass(val: object) -> TypeGuard[OptionDataclassType]:
    return is_dataclass(val) and not isinstance(val, type) and hasattr(val, "validate")


def _get_help_text(f: Field[object]) -> str:
    metadata = cast(Mapping[str, object], f.metadata)
    raw_help = metadata.get("help", "")
    return raw_help if isinstance(raw_help, str) else ""


def _get_field_value(obj: OptionDataclassType, field_name: str) -> object:
    return cast(object, getattr(obj, field_name))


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

    def _build_args(target_parser: argparse.ArgumentParser, obj: OptionDataclassType) -> None:
        """
        Extract arguments from the given dataclass and set them in the
        provided ArgumentParser instance.
        """
        for f in fields(obj):
            name = f.name.replace("_", "-")
            help_text = _get_help_text(f)
            field_type = cast(object, f.type)
            nested_val = _get_field_value(obj, f.name)

            if field_type is int:
                _ = target_parser.add_argument(f"--{name}", help=help_text, type=int, default=argparse.SUPPRESS)
            elif field_type is bool:
                _ = target_parser.add_argument(
                    f"--{name}", help=help_text, action=argparse.BooleanOptionalAction, default=None
                )
            elif isinstance(field_type, type) and issubclass(field_type, Enum):
                _ = target_parser.add_argument(
                    f"--{name}",
                    help=help_text,
                    default=argparse.SUPPRESS,
                    choices=[e.name.lower() for e in field_type],
                )
            elif _is_option_dataclass(nested_val):
                _build_args(target_parser, nested_val)

    _build_args(parser, JPFlags())
    return parser


def _extract_args(obj: OptionDataclassType, settings: Mapping[str, object]) -> bool:
    """
    Loop over fields in the object and try to extract the argument/setting
    data from the settings dictionary.
    """
    for f in fields(obj):
        field_type = cast(object, f.type)
        nested_val = _get_field_value(obj, f.name)

        # Handle nested dataclasses
        if _is_option_dataclass(nested_val):
            if not _extract_args(nested_val, settings):
                return False
            continue

        # Setting isn't specified, skip it and move on, it will get its default value.
        if f.name not in settings:
            continue

        value = settings[f.name]

        if field_type is bool:
            if value is None:
                # Defaults to None if not provided
                continue

            if not isinstance(value, bool):
                raise OptionsException(f"Expected bool for {f.name} but got {type(value).__name__}")
            setattr(obj, f.name, value)

        elif field_type is int:
            # Explicitly exclude bools since they are a subclass of int
            if not isinstance(value, int) or isinstance(value, bool):
                raise OptionsException(f"Expected int for {f.name} but got {type(value).__name__}")
            setattr(obj, f.name, value)

        elif isinstance(field_type, type) and issubclass(field_type, Enum):
            if not isinstance(value, str):
                raise OptionsException(f"Expected str for enum {f.name} but got {type(value).__name__}")
            try:
                setattr(obj, f.name, field_type[value.upper()])
            except KeyError as e:
                raise OptionsException(f"Invalid enum value for {f.name}: {value}") from e

        else:
            raise OptionsException(f"Invalid field type: {field_type}")

    # Run the object's options validation routine to make sure all values are good.
    return obj.validate()


def _get_option_names(obj: OptionDataclassType) -> set[str]:
    """
    Get a set containing all option names. This is used to detect
    invalid fields in the input settings.
    """
    names: set[str] = set()

    for f in fields(obj):
        field_type = cast(object, f.type)
        nested_val = _get_field_value(obj, f.name)

        if _is_option_dataclass(nested_val):
            names.update(_get_option_names(nested_val))
        elif field_type is int or field_type is bool or (isinstance(field_type, type) and issubclass(field_type, Enum)):
            names.add(f.name)

    return names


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


def parse_settings_file(file_path: str | Path, flags: JPFlags):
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


def create_default_settings_file() -> None:
    """
    Helper utility to generate a default toml settings file from the rando options.

    Manually write the toml fields and help text. The settings data is simple enough
    that introducing a new dependency on a toml writer just for this small utility is
    kind of a waste.
    """
    buffer = io.StringIO()

    def _get_options_data(obj: OptionDataclassType) -> None:
        """
        Get the options data from the dataclass and write it to the buffer in toml format.
        """
        for f in fields(obj):
            help_text = _get_help_text(f)
            field_type = cast(object, f.type)
            default_val = cast(object, f.default)
            nested_val = _get_field_value(obj, f.name)

            if field_type is int and isinstance(default_val, int):
                _ = buffer.write(f"# {help_text}\n")
                _ = buffer.write(f"{f.name} = {default_val}\n\n")
            elif field_type is bool and isinstance(default_val, bool):
                _ = buffer.write(f"# {help_text}\n")
                _ = buffer.write(f"{f.name} = {str(default_val).lower()}\n\n")
            elif isinstance(default_val, Enum):
                _ = buffer.write(f"# {help_text}\n")
                _ = buffer.write(f'{f.name} = "{default_val.name.lower()}"\n\n')
            elif _is_option_dataclass(nested_val):
                _get_options_data(nested_val)

    flags = JPFlags()
    _get_options_data(flags)
    with open("./settings.toml", "w", encoding="utf-8") as file:
        _ = file.write(buffer.getvalue())


def main():
    """
    Small helper main.  Eventually this could move into a tool or utility
    outside of this file.
    """
    create_default_settings_file()


if __name__ == "__main__":
    main()
