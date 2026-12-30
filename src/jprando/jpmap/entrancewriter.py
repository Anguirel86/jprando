import ctypes
from typing import TextIO, final

from jprando.jpmap.entrancetypes import (
    COORD_IDX_TABLE,
    ENTRANCE_DATA,
    JPRegion,
    OWEntrance,
)
from jprando.jpmap.jpmap import Connectors, ConnectorType, MapData
from jprando.rom.jprom import JPRom


@final
class CoordTableRecord(ctypes.LittleEndianStructure):
    x_coord: int = 0
    y_coord: int = 0
    z_coord: int = 0
    sentinel: int = 0

    _pack_ = 1
    _fields_ = [
        ("x_coord", ctypes.c_uint16),
        ("y_coord", ctypes.c_uint16),
        ("z_coord", ctypes.c_uint16),
        ("sentinel", ctypes.c_uint16),
    ]


@final
class EntranceTableRecord(ctypes.LittleEndianStructure):
    chunk_id: int = 0
    map_id: int = 0
    _pack_ = 1
    _fields_ = [
        ("chunk_id", ctypes.c_uint16),
        ("map_id", ctypes.c_uint16),
    ]


# Verify record sizes
assert ctypes.sizeof(CoordTableRecord) == 8
assert ctypes.sizeof(EntranceTableRecord) == 4


def _get_outdoor_entrances(map_data: MapData) -> Connectors:
    """
    Get a list of all outdoor building connectors.
    """
    outdoor_regions: list[JPRegion] = [
        JPRegion.OW_SOUTH_REGION,
        JPRegion.OW_CENTRAL_REGION,
        JPRegion.OW_NORTHWEST_REGION,
        JPRegion.OW_RAPTOR_NEST_REGION,
        JPRegion.OW_VISITOR_CENTER_ROOF,
    ]

    # Build up a list of all outdoor exits
    outdoor_entrances: Connectors = []
    for region in outdoor_regions:
        for exit in map_data.nodes[region].exits:
            if exit.type == ConnectorType.BUILDING:
                outdoor_entrances.append(exit)

    return outdoor_entrances


def write_entrance_spoilers(spoilers: TextIO, map_data: MapData) -> None:
    """
    Write entrance related spoiler data to the provided spoiler log file.
    """
    connectors = _get_outdoor_entrances(map_data)
    _ = spoilers.write("\nEntrances:\n")
    for conn in connectors:
        name = conn.name.replace("_", " ").title()
        _ = spoilers.write(f"{name:<30} -> {conn.to_node.name}\n")


def apply_entrance_rando(rom: JPRom, map_data: MapData):
    """
    Apply entrance rando for building entrances.
    """

    # Register symbols for the exit coord and map ID tables.
    _ = rom.symbols.register_symbol("Entrance Table", 0x8903, 15 * ctypes.sizeof(EntranceTableRecord))
    _ = rom.symbols.register_symbol("Coord Table", 0x893F, 13 * ctypes.sizeof(CoordTableRecord))

    # Get bounded region reader/writer objects for the tables
    entrance_table = rom.get_region("Entrance Table")
    coord_table = rom.get_region("Coord Table")

    # Build up a list of all outdoor exits
    outdoor_exits: Connectors = _get_outdoor_entrances(map_data)

    for conn in outdoor_exits:
        entr_data = ENTRANCE_DATA[OWEntrance(conn.name)]
        if conn.to_node.map_id is not None:
            # Write the new map id to the ROM table to redirect this entrance
            # Table entries are 4 bytes. The last 2 bytes are the little endian map id
            for idx in entr_data.building_table_idxs:
                with entrance_table.edit_record(EntranceTableRecord, idx) as record:
                    record.map_id = conn.to_node.map_id

            # Update the coord table. Determines where players end up on the
            # world map when leaving a building
            coord_idx = COORD_IDX_TABLE[conn.to_node.map_id]
            with coord_table.edit_record(CoordTableRecord, coord_idx) as record:
                record.x_coord = entr_data.coords.x
                record.y_coord = entr_data.coords.y
                record.z_coord = entr_data.coords.z
