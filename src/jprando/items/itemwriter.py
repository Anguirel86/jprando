from dataclasses import dataclass
from functools import singledispatchmethod
from typing import Final, Protocol

from jprando.asm import assemble
from jprando.asm import instructions as inst
from jprando.items.itemtypes import Battery, IDCard, Item, Treasure
from jprando.jpmap.entrancetypes import Location
from jprando.jpmap.jpmap import TreasureMap
from jprando.patches import Routine
from jprando.rom.jprom import JPRom


@dataclass(frozen=True)
class ItemData:
    """Store initialization data for items."""

    item: Treasure
    table_idx: int


# Map the treasure locations to their indexes in the overworld entity table
_OUTDOOR_LOCATION_INDEXES: Final[dict[Location, int]] = {
    Location.NORTHWEST_TRICERATOPS_EGG: 186,
    Location.NORTH_UTILITY_SHED_EGG: 187,
    Location.MOUNT_HAMMOND_EGG: 188,
    Location.NORTH_RAPTOR_NEST_EGG: 189,
    Location.REAR_VISITOR_CENTER_EGG: 190,
    Location.VISITOR_CENTER_ROOF_EGG: 191,
    Location.JUNGLE_TRICERATOPS_EGG: 192,
    Location.JUNGLE_TRAPS_EGG: 193,
    Location.JUNGLE_DEAD_END_EGG: 194,
    Location.MOUNT_NUBLAR_EGG: 195,
    Location.SOUTH_NUBLAR_EGG: 196,
    Location.EAST_CANAL_EGG: 197,
    Location.PARK_GATE_EGG: 198,
    Location.EAST_MOUNTAIN_EGG: 199,
    Location.EAST_HARBOR_EGG: 200,
    Location.EAST_RAPTOR_NEST_EGG: 201,
    Location.SHIP_ROOF_EGG: 202,
    Location.HELIPAD_EGG: 203,
    Location.JOHN_HAMMOND_ID_CARD: 263,
}

# Map ID cards to their ID card table memory index
_ID_CARD_INDEXES: Final[dict[IDCard, int]] = {
    IDCard.JOHN_HAMMOND: 0x0253,  # Already has an entry in the table
    IDCard.ELLIE_SATTLER: 0x0255,
    IDCard.ROBERT_MULDOON: 0x0257,
    IDCard.ALAN_GRANT: 0x0259,
    IDCard.DONALD_GENNARO: 0x025B,
    IDCard.RAY_ARNOLD: 0x025D,
    IDCard.DENNIS_NEDRY: 0x025F,
    IDCard.HENRY_WU: 0x0261,
    IDCard.IAN_MALCOLM: 0x0263,
}

# Map batteries to their memory indexes
# Batteries are stored as 8 bit flags, rather than the 16 bit flags
# used by ID cards.
# TODO: Figure out the 8 vs 16 bit flag issue
_BATTERY_INDEXES: Final[dict[Battery, int]] = {
    Battery.NORTH_UTILITY_SHED: 0x1DE4,
    Battery.RAPTOR_PEN: 0x1DE5,
    Battery.VISITOR_CENTER: 0x1DE6,
    Battery.BEACH_UTILITY_SHED: 0x1DE7,
    Battery.NUBLAR_UTILITY_SHED: 0x1DE8,
    Battery.SHIP: 0x1DE9,
}

# Map a progression item to its template index
_ITEM_TEMPLATE_INDEXES: Final[dict[Treasure, int]] = {
    IDCard.JOHN_HAMMOND: 8,
    IDCard.ELLIE_SATTLER: 101,
    IDCard.ROBERT_MULDOON: 102,
    IDCard.ALAN_GRANT: 103,
    IDCard.DONALD_GENNARO: 104,
    IDCard.RAY_ARNOLD: 105,
    IDCard.DENNIS_NEDRY: 106,
    IDCard.HENRY_WU: 107,
    IDCard.IAN_MALCOLM: 108,
    Battery.NORTH_UTILITY_SHED: 109,
    Battery.RAPTOR_PEN: 110,
    Battery.VISITOR_CENTER: 111,
    Battery.BEACH_UTILITY_SHED: 112,
    Battery.NUBLAR_UTILITY_SHED: 113,
    Battery.SHIP: 114,
}

# Template table rows are 12 bytes each
_template_row_size: Final[int] = 12


class TreasureWriterException(Exception):
    """Raised if errors occur while writing treasures to the ROM"""

    ...


class TreasureWriter(Protocol):
    """Protocol for classes that write treasures to the ROM"""

    def place_treasure(self, rom: JPRom, treasure: Treasure, location: Location) -> None: ...


class OutdoorTreasureWriter:
    """
    Writer class for outdoor treasures.

    These are items that show up on the overworld map.  This class will overwrite
    the item's entry in the entity table to apply item shuffle.

    NOTE: The game defines 431 entities on the overworld map.  These include the
          various item pickups as well as enemies and event triggers.
    """

    _entity_table_max_idx: int = 430  # 0-indexed, entity 431.
    _entity_table_start_addr: int = 0x00BA6F  # ROM (file) address of the table
    _entity_table_entry_size: int = 7  # 7 bytes per table entry

    def place_treasure(self, rom: JPRom, treasure: Treasure, location: Location):
        """
        Handle placing a treasure on the overworld map.
        """
        if location not in _OUTDOOR_LOCATION_INDEXES:
            raise TreasureWriterException(f"Location {location} is not an overworld treasure location")

        table_idx: int = _OUTDOOR_LOCATION_INDEXES[location]
        # Dispatch treasure writing to the appropriate sub-method based on treasure type
        self._write_treasure_entry(treasure, table_idx, rom)

    @singledispatchmethod
    def _write_treasure_entry(self, _treasure: Treasure, _index: int, _rom: JPRom) -> None:
        """Default if treasure type is unrecognized"""
        raise TreasureWriterException(f"Unsupported treasure type: {_treasure}")

    @_write_treasure_entry.register
    def _write_battery(self, treasure: Battery, index: int, rom: JPRom) -> None:
        """Write battery type treasure"""
        card_template_idx = _ITEM_TEMPLATE_INDEXES[treasure] * _template_row_size
        self._set_treasure_type(rom, index, card_template_idx, 0x082D)

    @_write_treasure_entry.register
    def _write_idcard(self, treasure: IDCard, index: int, rom: JPRom) -> None:
        """Write ID card type treasure"""
        card_template_idx = _ITEM_TEMPLATE_INDEXES[treasure] * _template_row_size
        self._set_treasure_type(rom, index, card_template_idx, 0x082B)

    @_write_treasure_entry.register
    def _write_item(self, _treasure: Item, index: int, rom: JPRom) -> None:
        """Write raptor egg type treasure"""
        # NOTE: This will need to expand if we ever add more generic filler type
        #       items like med kits, ammo, or extra lives.
        egg_property_idx: int = 0x3C
        self._set_treasure_type(rom, index, egg_property_idx, 0x0000)

    def _set_treasure_type(self, rom: JPRom, index: int, property_idx: int, subtype: int) -> None:
        """
        Update the outdoor entity table at the given index with the new type.
        """
        if index < 0 or index > self._entity_table_max_idx:
            raise TreasureWriterException(f"Invalid table index: {index}")

        addr = self._entity_table_start_addr + (index * self._entity_table_entry_size)
        rom.write(addr, property_idx.to_bytes(2, byteorder="little"))
        rom.write(addr + 4, subtype.to_bytes(2, byteorder="little"))


def write_treasures(rom: JPRom, treasure_map: TreasureMap):
    """
    Write treasures back to the ROM.
    """
    outdoor_writer = OutdoorTreasureWriter()
    for loc, treasure in treasure_map.items():
        if loc in _OUTDOOR_LOCATION_INDEXES:
            outdoor_writer.place_treasure(rom, treasure, loc)
            print(f"Placing {treasure} in {loc}")


def _add_new_item_templates(rom: JPRom) -> None:
    """
    Add the new item templates for ID cards, batteries, and AP item.

    NOTE: Must be called after the table is moved so there is enough
          space allocated for the new items.
    """
    table_symbol = rom.symbols.get_symbol_data("Item Template Table")
    if table_symbol is None:
        raise TreasureWriterException("Item Template Table symbol doesn't exist.")

    # Add the ID cards - Copy Hammond's ID card data as a base
    # Hammonds card data is at index 8 in the table
    card_template_data = bytearray(rom.read(table_symbol.addr + (8 * _template_row_size), _template_row_size))
    for card, idx in _ID_CARD_INDEXES.items():
        if card == IDCard.JOHN_HAMMOND:
            continue

        card_template_data[4:6] = idx.to_bytes(2, byteorder="little")
        template_idx = _ITEM_TEMPLATE_INDEXES[card]
        addr = table_symbol.addr + (template_idx * _template_row_size)
        rom.write(addr, bytes(card_template_data))

    # Add battery entries
    # NOTE: Batteries do not have an existing sprite
    #       Use the extra life for now until I get tiles made
    batt_template_data = bytearray(rom.read(table_symbol.addr + (6 * _template_row_size), _template_row_size))
    for battery, idx in _BATTERY_INDEXES.items():
        batt_template_data[4:6] = idx.to_bytes(2, byteorder="little")
        template_idx = _ITEM_TEMPLATE_INDEXES[battery]
        addr = table_symbol.addr + (template_idx * _template_row_size)
        rom.write(addr, bytes(batt_template_data))


def _relocate_item_template_table(rom: JPRom) -> None:
    """
    The item template table needs to be moved so that it can be expanded.  There isn't
    any free space directly after it in its original location.

    This will append 16 new entries to the table, pre-populated with all zeroes.

    -- Init code that writes the template table values to WRAM
    -- LDAs already use long indexed addressing, so we can just drop
    -- in our own with the updated table base address.
    81B451  BF B3 B5 81    LDA $81B5B3,X
    81B455  99 72 53       STA $5372,Y
    81B458  BF B5 B5 81    LDA $81B5B5,X
    81B45C  99 F6 3B       STA $3BF6,Y
    81B45F  BF B7 B5 81    LDA $81B5B7,X
    81B463  99 CA 43       STA $43CA,Y
    81B466  BF B9 B5 81    LDA $81B5B9,X
    81B46A  99 22 34       STA $3422,Y
    81B46D  BF BB B5 81    LDA $81B5BB,X
    81B471  99 38 30       STA $3038,Y
    81B474  BF BD B5 81    LDA $81B5BD,X
    81B478  99 0C 38       STA $380C,Y
    """
    # Read the existing table
    template_table_start = rom.from_cpu_addr(0x81B5B3)
    read_size = 101 * _template_row_size  # num entries * size (bytes) per entry
    table_data = bytearray(rom.read(template_table_start, read_size))
    table_data.extend(bytes(16 * _template_row_size))

    # Allocate free space for the new table plus some new entry space
    new_table_addr = rom.reserve(len(table_data), name="Item Template Table")
    rom.write(new_table_addr, bytes(table_data))

    # Update ROM pointers to use the new table location
    # The only place that appears to read this table is the init routine.
    init_write_addrs = range(0x81B451, 0x81B478, 7)
    for idx, patch_addr in enumerate(init_write_addrs):
        read_addr = rom.to_cpu_addr(new_table_addr) + (idx * 2)
        patch: Routine = [inst.LDA(read_addr, inst.AddressingMode.LNG_X)]
        rom.write(rom.from_cpu_addr(patch_addr), assemble.assemble(patch))


def apply_item_table_patch(rom: JPRom):
    """
    Apply the patch to modify/update the entity and template tables.
    """
    _relocate_item_template_table(rom)
    _add_new_item_templates(rom)
