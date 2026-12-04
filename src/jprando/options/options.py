import argparse
import io
import tomllib
from dataclasses import Field, dataclass, field, fields, is_dataclass
from enum import Enum, auto
from pathlib import Path
from typing import Any, ClassVar, Protocol, get_type_hints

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


class OptionDataclassType(Protocol):
    """
    Protocol for typehinting options dataclasses
    """

    __dataclass_fields__: ClassVar[dict[str, Field[Any]]]  # pyright: ignore[reportExplicitAny]

    def validate(self) -> bool: ...


def get_arg_parser() -> argparse.ArgumentParser:
    """
    Get an arg parse instance for the rando.
    """
    parser = argparse.ArgumentParser(description="Jurassic Park (SNES) Randomizer")

    # Start with the options that aren't part of the JPFlags object
    _ = parser.add_argument("--input-file", help="Path for the vanilla input ROM file", type=str)
    _ = parser.add_argument("--output-file", help="Path for the modified output ROM file", type=str)
    _ = parser.add_argument("--settings-file", help="Path for a TOML settings file", type=str)
    _ = parser.add_argument("--seed", help="RNG seed value", type=str)

    def _build_args(parser: argparse.ArgumentParser, obj: OptionDataclassType):
        """
        Extract arguments from the given dataclass and set them in the
        provided ArgumentParser instance.
        """
        hints = get_type_hints(type(obj))

        for f in fields(obj):
            name = f.name.replace("_", "-")
            help_text: str = f.metadata.get("help", "")  # pyright: ignore[reportAny]
            field_type = hints[f.name]  # pyright: ignore[reportAny]

            if field_type is int:
                _ = parser.add_argument(f"--{name}", help=help_text, type=int, default=argparse.SUPPRESS)
            elif field_type is bool:
                _ = parser.add_argument(f"--{name}", help=help_text, action="store_true", default=argparse.SUPPRESS)
            elif isinstance(f.default, Enum):
                _ = parser.add_argument(
                    f"--{name}", default=argparse.SUPPRESS, choices=[e.name.lower() for e in type(f.default)]
                )
            else:
                _build_args(parser, getattr(obj, f.name))  # pyright: ignore[reportAny]

    _build_args(parser, JPFlags())
    return parser


def _extract_args(obj: OptionDataclassType, settings: dict[str, Any]) -> bool:  # pyright: ignore[reportExplicitAny]
    """
    Loop over fields in the object and try to extract the argument/setting
    data from the settings dictionary.
    """
    hints = get_type_hints(type(obj))

    for f in fields(obj):
        field_type = hints[f.name]  # pyright: ignore[reportAny]
        # Handle nested dataclasses
        if is_dataclass(field_type):  # pyright: ignore[reportAny]
            if not _extract_args(getattr(obj, f.name), settings):  # pyright: ignore[reportAny]
                return False
            continue

        # Setting isn't specified, skip it and move on, it will get its default value.
        if f.name not in settings:
            continue

        value = settings[f.name]  # pyright: ignore[reportAny]
        if field_type is bool:
            if not isinstance(value, bool):
                raise OptionsException(f"Expected bool for {f.name} but got {type(value).__name__}")  # pyright: ignore[reportAny]
            setattr(obj, f.name, value)
        elif field_type is int:
            # Explicitly exclude bools since they are a subclass of int
            if not isinstance(value, int) or isinstance(value, bool):
                raise OptionsException(f"Expected int for {f.name} but got {type(value).__name__}")
            setattr(obj, f.name, value)
        elif isinstance(field_type, type) and issubclass(field_type, Enum):
            try:
                setattr(obj, f.name, field_type[value.upper()])  # pyright: ignore[reportAny]
            except (AttributeError, KeyError) as e:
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

    hints = get_type_hints(type(obj))
    for f in fields(obj):
        field_type = hints[f.name]  # pyright: ignore[reportAny]
        if is_dataclass(field_type):  # pyright: ignore[reportAny]
            names.update(_get_option_names(getattr(obj, f.name)))  # pyright: ignore[reportAny]
        elif field_type in (int, bool) or isinstance(f.default, Enum):
            names.add(f.name)

    return names


def _validate_settings(obj: OptionDataclassType, settings: dict[str, Any]):  # pyright: ignore[reportExplicitAny]
    valid_names = _get_option_names(obj)

    # These are not part of the dataclasses, but are valid
    # options for the rando
    valid_names.update(["input_file", "output_file", "settings_file", "seed"])

    for name in settings:
        if name not in valid_names:
            raise OptionsException(f"Unknown option: {name}")


def to_flag_data(args: argparse.Namespace, flags: JPFlags):
    """
    Build a JPFlags object from the argparse namespace.

    Order or argument precedence is:
        - Command line
        - Settings file
        - Defaults
    """
    if hasattr(args, "settings_file"):
        parse_settings_file(args.settings_file, flags)  # pyright: ignore[reportAny]

    arg_vars = vars(args)
    _ = _extract_args(flags, arg_vars)
    _validate_settings(flags, arg_vars)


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


def parse_settings_file_data(file_data: io.StringIO, flags: JPFlags):
    """
    Parse data from a settings file into JPFlags

    Settings are specified in TOML format, stored in a StringIO.
    """
    settings = tomllib.loads(file_data.getvalue())
    _ = _extract_args(flags, settings)
    _validate_settings(flags, settings)


def create_default_settings_file():
    """
    Helper utility to generate a default toml settings file from the rando options.

    Manually write the toml fields and help text.  The settings data is simple enough
    that introducing a new dependency on a toml writer just for this small utility is
    kind of a waste.
    """
    buffer = io.StringIO()

    def _get_options_data(obj: OptionDataclassType):
        """
        Get the options data from the dataclass and write it to the buffer in toml format.
        """
        hints = get_type_hints(type(obj))

        for f in fields(obj):
            help_text = f.metadata.get("help", "")  # pyright: ignore[reportAny]
            field_type = hints[f.name]  # pyright: ignore[reportAny]

            if field_type is int:
                _ = buffer.write(f"# {help_text}\n")
                _ = buffer.write(f"{f.name} = {f.default}\n\n")
            elif field_type is bool:
                _ = buffer.write(f"# {help_text}\n")
                _ = buffer.write(f"{f.name} = {str(f.default).lower()}\n\n")
            elif isinstance(f.default, Enum):
                _ = buffer.write(f"# {help_text}\n")
                _ = buffer.write(f"{f.name} = {f.default}\n\n")
            else:
                _get_options_data(getattr(obj, f.name))  # pyright: ignore[reportAny]

    flags = JPFlags()
    _get_options_data(flags)
    with open("./settings.toml", "w") as file:
        _ = file.write(buffer.getvalue())


def main():
    """
    Small helper main.  Eventually this could move into a tool or utility
    outside of this file.
    """
    create_default_settings_file()


if __name__ == "__main__":
    main()
