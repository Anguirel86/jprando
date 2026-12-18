from enum import StrEnum, auto
from typing import TypeAlias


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


class Item(StrEnum):
    EGG = auto()


Treasure: TypeAlias = IDCard | Battery | Item | None  # noqa: UP040
