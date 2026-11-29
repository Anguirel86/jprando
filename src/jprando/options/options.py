import argparse
import io
import tomllib
from dataclasses import Field, dataclass, field, fields
from enum import Enum, auto
from pathlib import Path
from typing import Any, ClassVar, Protocol


class OptionsException(Exception):
    pass

# Help text strings for args
_help_text_strings: dict[str, str] = {
    # Main args
    "eggs-required": "Number of raptor eggs required to beat the game",
    "entrance-rando": "Apply overworld entrance randomization",
    "multiworld": "Apply Archipelago multiworld patches",

    # QoL args
    "passive-health-regen": "Enable slow, passoive health regen",
    "infinite-lives": "Grant infinite lives, no game overs",
    "infinite-cattle-prod": "Cattle prod battery never runs out",
    "infinite-ammo": "Primary and secondary weapons never run out of ammo",
    "linked-gates": "Opening one overworld gate opens them all",
    "warp-home": "Hold start and press select to warp back to the start or to the building entrance when inside"
}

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
    passive_health_regen: bool = False
    infinite_lives: bool = False
    infinite_cattle_prod: bool = False
    infinite_ammo: bool = False
    linked_gates: bool = False
    warp_home:bool = False

    def validate(self) -> bool:
        # All bools, nothing to validate
        return True

@dataclass
class JPFlags:
    """
    Collection of flags/settings for JPRando

    NOTE: All option (field) names must be unique across all subgroups
    """
    eggs_required: int = 18
    entrance_rando: bool = False
    multiworld: bool = False
    qol_flags: QoLFlags = field(default_factory=QoLFlags)

    def validate(self) -> bool:
        """
        Validate user settings.
        """
        # The only setting that actually need validation is the egg count.
        if  self.eggs_required < 0 or self.eggs_required > 18:
            raise OptionsException(f"Invalid egg count ({self.eggs_required}). Valid values: [0 - 18]")
        return True

class OptionDataclassInstance(Protocol):
    """
    Protocol for typehinting options dataclasses
    """
    __dataclass_fields__: ClassVar[dict[str, Field[Any]]]
    def validate(self) -> bool:
        ...

def get_arg_parser() -> argparse.ArgumentParser:
    """
    Get an arg parse instance for the rando.
    """
    parser = argparse.ArgumentParser(description="Jurassic Park (SNES) Randomizer")

    # Start with the options that aren't part of the JPFlags object
    parser.add_argument("--input-file", help="Path for the vanilla input ROM file")
    parser.add_argument("--output-file", help="Path for the modified output ROM file")
    parser.add_argument("--settings-file", help="Path for a TOML settings file")

    def _build_args(parser: argparse.ArgumentParser, obj: OptionDataclassInstance):
        """
        Extract arguments from the given dataclass and set them in the
        provided ArgumentParser instance.
        """
        for f in fields(obj):
            name = f.name.replace("_", "-")
            help_text = _help_text_strings.get(name, "")
            if f.type is int:
                parser.add_argument(f"--{name}", help=help_text, default=f.default)
            elif f.type is bool:
                parser.add_argument(f"--{name}", help=help_text, action="store_true", default=None)
            else:
                _build_args(parser, getattr(obj, f.name))

    _build_args(parser, JPFlags())
    return parser

def _extract_args(obj: OptionDataclassInstance, settings: dict):
    """
    Loop over fields in the object and try to extract the argument/setting
    data from the settings dictionary.
    """
    for f in fields(obj):
        if f.type is int or f.type is bool:
            # TODO: Handle non int/bool values (enum choice, etc.)
           if f.name in settings:
               setattr(obj, f.name, f.type(settings[f.name]))
        else:
            _extract_args(getattr(obj, f.name), settings)

    obj.validate()

def to_flag_data(arg_namespace: argparse.Namespace, flags: JPFlags):
    """
    Build a JPFlags object from the argparse namespace.
    """
    arg_data = vars(arg_namespace)
    _extract_args(flags, arg_data)

def parse_settings_file(file_path: str | Path) -> JPFlags:
    """
    Parse a settings file into JP flags.

    Settings files use TOML format to specify game arguments.
    """
    with open(file_path, "r", encoding="utf-8") as file:
        buffer = io.StringIO(file.read())
        return parse_settings_file_data(buffer)

def parse_settings_file_data(file_data: io.StringIO) -> JPFlags:
    """
    Parse data from a settings file into JPFlags

    Settings are specified in TOML format, stored in a StrinIO.
    """
    flags: JPFlags = JPFlags()
    settings = tomllib.loads(file_data.getvalue())
    _extract_args(flags, settings)

    return flags
