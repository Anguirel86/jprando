from enum import StrEnum, auto
from typing import Final, TypeAlias


class IDCard(StrEnum):
    JOHN_HAMMOND = auto()
    ELLIE_SATTLER = auto()
    ROBERT_MULDOON = auto()
    ALAN_GRANT = auto()
    DONALD_GENNARO = auto()
    RAY_ARNOLD = auto()
    DENNIS_NEDRY = auto()
    HENRY_WU = auto()
    IAN_MALCOLM = auto()


class Battery(StrEnum):
    NORTH_UTILITY_SHED = auto()
    RAPTOR_PEN = auto()
    VISITOR_CENTER = auto()
    BEACH_UTILITY_SHED = auto()
    NUBLAR_UTILITY_SHED = auto()
    SHIP = auto()


# TODO: Add nerve gas and APItem when needed
class Item(StrEnum):
    EGG = auto()


class Filler(StrEnum):
    FIRST_AID_KIT = auto()
    PRIMARY_AMMO = auto()
    SECONDARY_AMMO = auto()


class Trap(StrEnum):
    DILOPHOSAUR_SPIT_TRAP = auto()
    SHOCK_TRAP = auto()


Treasure: TypeAlias = IDCard | Battery | Item | Filler | Trap | None  # noqa: UP040


def _encode_items() -> dict[Treasure, int]:
    """
    Get a mapping of treasures to their encoded ID values.

    These are used for item delivery in the AP mailbox code.
    """
    item_data: dict[Treasure, int] = {}
    item_data[Item.EGG] = 0x01

    # for idx, item in enumerate(Item):
    #    item_data[item] = idx

    for idx, item in enumerate(IDCard):
        item_data[item] = 0x10 | idx

    for idx, item in enumerate(Battery):
        item_data[item] = 0x20 | idx

    for idx, item in enumerate(Filler):
        item_data[item] = 0x30 | idx

    for idx, item in enumerate(Trap):
        item_data[item] = 0x40 | idx

    return item_data


# Mapping of items to their encoded values for use with the
# AP item delivery code.
_ENCODED_ITEMS: Final[dict[Treasure, int]] = _encode_items()


def get_encoded_item(item: Treasure) -> int:
    """
    Get the encoded integer ID for the given treasure
    """
    assert item in _ENCODED_ITEMS, f"Encoded item ID not defined for {item}"
    return _ENCODED_ITEMS[item]
