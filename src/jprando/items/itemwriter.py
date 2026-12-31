import ctypes
from functools import singledispatchmethod
from typing import Final, Protocol, final

from jprando.asm import assemble
from jprando.asm import instructions as inst
from jprando.asm.instructions import AddressingMode as am
from jprando.items import itemtypes
from jprando.items.itemtypes import Battery, IDCard, Item, Treasure
from jprando.jpmap.entrancetypes import Location
from jprando.jpmap.jpmap import TreasureMap
from jprando.patches import Routine
from jprando.rom import memory
from jprando.rom.jprom import JPRom


@final
class OutdoorEntityRecord(ctypes.LittleEndianStructure):
    template_idx: int = 0
    coords: int = 0
    entity_subtype: int = 0
    elevation: int = 0

    _pack_ = 1
    _fields_ = [
        ("template_idx", ctypes.c_uint16),
        ("coords", ctypes.c_uint16),
        ("entity_subtype", ctypes.c_uint16),
        ("elevation", ctypes.c_uint8),
    ]


@final
class TemplateTableRecord(ctypes.LittleEndianStructure):
    field1: int = 0
    count: int = 0
    index: int = 0
    field4: int = 0
    entity_type: int = 0
    field6: int = 0

    _pack_ = 1
    _fields_ = [
        ("field1", ctypes.c_uint16),
        ("count", ctypes.c_uint16),
        ("index", ctypes.c_uint16),
        ("field4", ctypes.c_uint16),
        ("entity_type", ctypes.c_uint16),
        ("field6", ctypes.c_uint16),
    ]


# Verify record size
assert ctypes.sizeof(OutdoorEntityRecord) == 7
assert ctypes.sizeof(TemplateTableRecord) == 12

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

_INDOOR_BATTERY_LOCATIONS: Final[dict[Location, int]] = {
    Location.NORTH_UTILITY_SHED_BATTERY: 0,
    Location.RAPTOR_PEN_BATTERY: 1,
    Location.VISITOR_CENTER_BATTERY: 2,
    Location.BEACH_UTILITY_SHED_BATTERY: 3,
    Location.NUBLAR_UTILITY_SHED_BATTERY: 4,
    Location.SHIP_BATTERY: 5,
}

_INDOOR_CARD_LOCATIONS: Final[dict[Location, int]] = {
    # Nublar Utility Shed
    Location.DONALD_GENNARO_ID_CARD: 4,
    # Beach Utility Shed
    Location.DENNIS_NEDRY_ID_CARD: 6,
    Location.RAY_ARNOLD_ID_CARD: 5,
    # Visitor Center,
    Location.ALAN_GRANT_ID_CARD: 3,
    # Raptor Pen
    Location.IAN_MALCOLM_ID_CARD: 8,
    Location.ROBERT_MULDOON_ID_CARD: 2,
    # Ship
    Location.HENRY_WU_ID_CARD: 7,
    Location.ELLIE_SATLER_ID_CARD: 1,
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
_template_row_size: Final[int] = ctypes.sizeof(TemplateTableRecord)


class TreasureWriterException(Exception):
    """Raised if errors occur while writing treasures to the ROM"""


class TreasureWriter(Protocol):
    """Protocol for classes that write treasures to the ROM"""

    def place_treasure(self, rom: JPRom, treasure: Treasure, location: Location) -> None: ...


class IndoorTreasureWriter:
    """
    Writer class for indoor treasures.
    """

    def place_treasure(self, rom: JPRom, treasure: Treasure, location: Location):
        """
        Place treasure for an indoor location.
        """
        batt_loc = location in _INDOOR_BATTERY_LOCATIONS
        card_loc = location in _INDOOR_CARD_LOCATIONS
        if not batt_loc and not card_loc:
            raise TreasureWriterException(f"Location {location} is not an indoor treasure location")

        encoded_item = itemtypes.get_encoded_item(treasure)
        if batt_loc:
            idx = _INDOOR_BATTERY_LOCATIONS[location]
            batt_table = rom.get_region("Battery Pickup Table - Indoor")
            # 1 byte per entry
            batt_table.write_entry(idx, 1, encoded_item.to_bytes(1))
        elif card_loc:
            idx = _INDOOR_CARD_LOCATIONS[location]
            card_table = rom.get_region("ID Card Pickup Table - Indoor")
            # 2 bytes per entry
            card_table.write_entry(idx, 2, encoded_item.to_bytes(2, byteorder="little"))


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
        batt_template_idx = _ITEM_TEMPLATE_INDEXES[treasure] * _template_row_size
        self._set_treasure_type(rom, index, batt_template_idx, 0x082D)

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

    def _set_treasure_type(self, rom: JPRom, index: int, template_idx: int, subtype: int) -> None:
        """
        Update the outdoor entity table at the given index with the new type.
        """
        entity_table = rom.get_region("Outdoor Entity Table")
        with entity_table.edit_record(OutdoorEntityRecord, index) as record:
            record.template_idx = template_idx
            record.entity_subtype = subtype


def write_treasures(rom: JPRom, treasure_map: TreasureMap):
    """
    Write treasures back to the ROM.
    """
    outdoor_writer = OutdoorTreasureWriter()
    indoor_writer = IndoorTreasureWriter()
    for loc, treasure in treasure_map.items():
        if treasure is None:
            raise TreasureWriterException(f"No treasure for location {loc}")

        if loc in _OUTDOOR_LOCATION_INDEXES:
            outdoor_writer.place_treasure(rom, treasure, loc)
        elif loc in _INDOOR_BATTERY_LOCATIONS or loc in _INDOOR_CARD_LOCATIONS:
            indoor_writer.place_treasure(rom, treasure, loc)
        else:
            raise TreasureWriterException(f"Unknown treasure locations {loc}")


def _patch_outdoor_egg_pickup(rom: JPRom) -> None:
    """
    Patch the outdoor egg pickup routine to run through the common item delivery pipeline.

    80CE52  CE 0F 0E       DEC $0E0F    -- Decrements the eggs remaining counter
    80CE55  D0 06          BNE $80CE5D
    80CE57  A9 FF FF       LDA #$FFFF
    80CE5A  8D 89 02       STA $0289    -- Set the all eggs collected flag if applicable
    80CE5D  A9 FF FF       LDA #$FFFF
    80CE60  8D 11 0E       STA $0E11    -- Triggers the eggs remaining textbox
    80CE63  9E 38 30       STZ $3038,X  -- Removes the egg from the map entities table
    80CE66  A9 8F 00       LDA #$008F
    80CE69  22 71 9B 83    JSL $839B71
    """
    encoded_egg = itemtypes.get_encoded_item(Item.EGG)
    patch: Routine = [
        # Zero out the world entity tracker for this egg
        inst.LDA(0x0000, am.IMM16),
        inst.STA(0x7E3038, am.LNG_X),
        # Skip the eggs textbox and "all eggs collected" flag
        #  - The item deliver pipeline will handle them.
        # Send the egg through the pipeline
        inst.SEP(0x20, am.IMM8),
        inst.LDA(encoded_egg, am.IMM8),
        inst.STA(memory.LOCAL_ITEM_MAILBOX_ADDR, am.LNG),
        inst.REP(0x20, am.IMM8),
        # Trigger the collection sound effect
        inst.LDA(0x008F, am.IMM16),
        inst.JSL(0x839B71, am.LNG),
        inst.RTL(),
    ]
    assembled_patch = assemble.assemble(patch)
    patch_writer = rom.reserve(len(assembled_patch), "Patch - Outdoor Egg Pickup")
    patch_writer.write(assembled_patch)

    hook: Routine = [inst.JSL(rom.to_cpu_addr(patch_writer.address), am.LNG)]
    hook_addr = rom.from_cpu_addr(0x80CE52)
    hook_end = rom.from_cpu_addr(0x80CE6F)
    rom.write_patch_with_padding(hook_addr, hook_end, assemble.assemble(hook))


def _patch_outdoor_battery_and_id_pickup(rom: JPRom) -> None:
    """
    Patch the outdoor item pickup routine to add a handler for batteries and ID cards.
    These essentially do the same thing now, so we can combine their handlers.

    80C2F2  BD E0 3F       LDA $3FE0,X   -- Load item subtype
    80C2F5  29 FF 01       AND #$01FF    -- Bottom 9 bits only

                                         -- Dispatch based on type
    80C2F8  C9 2A 00       CMP #$002A    -- Extra life
    80C2FB  F0 0B          BEQ $80C308
    80C2FD  C9 2C 00       CMP #$002C    -- Med kit
    80C300  F0 11          BEQ $80C313
    80C302  C9 2B 00       CMP #$002B    -- ID card  -- Hook here at the end
    80C305  F0 17          BEQ $80C31E
    80C307  60             RTS
    """
    patch: Routine = [
        inst.CMP(0x002B, am.IMM16),
        inst.BEQ("pickup handler"),
        inst.CMP(0x002D, am.IMM16),
        inst.BNE("end"),
        "pickup handler",
        inst.SEP(0x20, am.IMM8),
        inst.LDA(0x7E43CA, am.LNG_X),
        inst.TAX(),
        # The item index field has been repurposed as an encoded item ID.
        # Feed this into the generic item delivery pipeline
        inst.STA(memory.LOCAL_ITEM_MAILBOX_ADDR, am.LNG),
        inst.REP(0x20, am.IMM8),  # Back to 16 bit accumulator mode
        # Play the ID card pickup sound effect
        inst.LDA(0x00A8, am.IMM16),
        inst.JSL(0x839B71, am.LNG),
        "end",
        inst.JMP(0x80C307, am.LNG),
    ]

    assembled_patch = assemble.assemble(patch)
    patch_writer = rom.reserve(len(assembled_patch), name="Battery Pickup Handler - Outdoor")
    patch_writer.write(assembled_patch)

    hook: Routine = [
        inst.JMP(rom.to_cpu_addr(patch_writer.address), am.LNG),
        inst.NOP(),
    ]
    rom.write_raw(rom.from_cpu_addr(0x80C302), assemble.assemble(hook))

    # NOTE: We could technically free the old card handling routine here
    #       [0x803C1E - 0x803C2E]


def _patch_indoor_id_card_pickup(rom: JPRom) -> None:
    """
    Patch the indoor ID card pickup routine to the flag into owned/collected portions.
    Also handle any type of item, not just ID cards.

    A1A388  B9 D8 AE       LDA $AED8,Y    -- Grab card index from map data
    A1A38B  AA             TAX
    A1A38C  A9 FF FF       LDA #$FFFF     -- Hook here
    A1A38F  9F 53 02 80    STA $800253,X  -- Write 0xFFFF to the collected card index
    A1A393  BF B0 DF A4    LDA $A4DFB0,X  -- Load string index?
    A1A397  22 0D DF A4    JSL $A4DF0D    -- Display string?
    A1A39B  A9 A8 00       LDA #$00A8     -- Load card pickup sound effect
    A1A39E  20 4D B5       JSR $B54D      -- Play sound effect
    A1A3A1  6B             RTL
                         ----------------
    """
    card_table_sym = rom.symbols.get_symbol_data("ID Card Pickup Table - Indoor")
    if card_table_sym is None:
        raise TreasureWriterException("Indoor ID card pickup table symbol doesn't exist.")

    patch: Routine = [
        # Set the flag for this item location
        inst.LDA(memory.ID_TABLE_BASE, am.LNG_X),
        inst.ORA(memory.CHECKED_ID_CARD_LOC, am.IMM16),
        inst.STA(memory.ID_TABLE_BASE, am.LNG_X),
        # Get the actual item and send it through the item delivery pipeline
        inst.SEP(0x20),
        inst.LDA(rom.to_cpu_addr(card_table_sym.addr), am.LNG_X),
        inst.BEQ("end"),
        inst.STA(memory.LOCAL_ITEM_MAILBOX_ADDR, am.LNG),
        "end",
        inst.REP(0x20),
        inst.RTL(),
    ]
    assembled_patch = assemble.assemble(patch)
    patch_writer = rom.reserve(len(assembled_patch), "Patch: Indoor ID Card Pickup")
    patch_writer.write(assembled_patch)

    hook: Routine = [
        inst.JSL(rom.to_cpu_addr(patch_writer.address), am.LNG),
    ]
    hook_addr = rom.from_cpu_addr(0xA1A38C)
    # NOTE: This leaves in the old string display and sound effect
    #       We'll hijack these later.
    hook_end = rom.from_cpu_addr(0xA1A392)
    rom.write_patch_with_padding(hook_addr, hook_end, assemble.assemble(hook))


def _patch_indoor_battery_pickup(rom: JPRom) -> None:
    """
    Patch the battery routines to split the flags into "collected" and "owned" and handle
    non-battery items.

    The battery flags are one byte each.
    0x00 - Uncollected
    0xFF - Collected

    Split this byte in half, so that 0x0F means the location has been checked
    and 0xF0 means the battery item has been obtained.


    A1A652  AE B5 16       LDX $16B5      -- Load current map
    A1A655  BF 70 A6 A1    LDA $A1A670,X  -- Get battery index from the table
    A1A659  29 FF 00       AND #$00FF     -- Isolate only the byte we care about
    A1A65C  AA             TAX
    A1A65D  E2 20          SEP #$20
                                          -- Hook here, index into our own table and set the item
                                          -- to the AP item delivery mailbox and let the existing
                                          -- item delivery code handle item disambiguation for us.
    A1A65F  A9 FF          LDA #$FF
    A1A661  9D E4 1D       STA $1DE4,X    -- Set this battery as acquired
    A1A664  C2 20          REP #$20
    A1A666  A9 FF FF       LDA #$FFFF
    A1A669  8D 69 02       STA $0269      -- Set the "current building's battery" flag
    """

    batt_table_sym = rom.symbols.get_symbol_data("Battery Pickup Table - Indoor")
    if batt_table_sym is None:
        raise TreasureWriterException("Indoor battery pickup table symbol doesn't exist.")

    patch: Routine = [
        # X holds the battery index
        # Store the flag for this location
        # Currently in 8 bit accumulator mode
        inst.LDA(memory.BATT_TABLE_START, am.LNG_X),
        inst.ORA(memory.CHECKED_BATT_LOC, am.IMM8),
        inst.STA(memory.BATT_TABLE_START, am.LNG_X),
        # Read the actual item type from our table and store it to the
        # item delivery mailbox address.
        inst.LDA(rom.to_cpu_addr(batt_table_sym.addr), am.LNG_X),
        inst.BEQ("end"),  # TODO: Eventual special handling for APItem type?
        inst.STA(memory.LOCAL_ITEM_MAILBOX_ADDR, am.LNG),
        "end",
        inst.REP(0x20),  # Back to 16 bit accumulator mode
        inst.RTL(),
    ]
    assembled_patch = assemble.assemble(patch)
    patch_writer = rom.reserve(len(assembled_patch), "Patch: Indoor Battery Pickup")
    patch_writer.write(assembled_patch)

    hook: Routine = [inst.JSL(rom.to_cpu_addr(patch_writer.address), am.LNG)]
    hook_addr = rom.from_cpu_addr(0xA1A65F)
    hook_end = rom.from_cpu_addr(0xA1A66C)
    rom.write_patch_with_padding(hook_addr, hook_end, assemble.assemble(hook))


def _add_indoor_item_tables(rom: JPRom) -> None:
    """
    Add custom item tables for indoor battery and ID card locations.

    In vanilla, the game uses the current map ID to index into a table of
    battery flag offsets, which then gets used to toggle the correct
    battery flag.  We're creating a separate item table that mimics the
    battery table, but instead holds an item ID that can be fed into the
    AP item delivery code.
    """
    batt_table = rom.reserve(len(Battery), name="Battery Pickup Table - Indoor")
    card_table = rom.reserve(len(IDCard) * 2, name="ID Card Pickup Table - Indoor")
    # Probably not necessary, but initialize them to all zeroes
    batt_table.memset(0x00)
    card_table.memset(0x00)


def _add_new_item_templates(rom: JPRom) -> None:
    """
    Add the new item templates for ID cards, batteries, and AP item.

    In vanilla, the index field is used to determine what index in WRAM to write when
    this item is acquired.  We're repurposing this field as an item ID that gets fed
    into the generic item delivery pipeline.

    NOTE: Must be called after the table is moved so there is enough
          space allocated for the new items.
    """
    table_data = rom.get_region("Item Template Table")

    # Add the ID cards - Copy Hammond's ID card data as a base
    # Hammonds card data is at index 8 in the table
    card_template = table_data.read_entry(8, _template_row_size)
    for card in IDCard:
        with table_data.edit_record(TemplateTableRecord, _ITEM_TEMPLATE_INDEXES[card]) as record:
            _ = ctypes.memmove(ctypes.byref(record), card_template, ctypes.sizeof(TemplateTableRecord))
            record.index = itemtypes.get_encoded_item(card)

    # Add battery entries
    # NOTE: Batteries do not have an existing sprite
    #       Use the extra life for now until I get tiles made
    batt_template = table_data.read_entry(6, _template_row_size)
    for batt in Battery:
        with table_data.edit_record(TemplateTableRecord, _ITEM_TEMPLATE_INDEXES[batt]) as record:
            _ = ctypes.memmove(ctypes.byref(record), batt_template, ctypes.sizeof(TemplateTableRecord))
            record.index = itemtypes.get_encoded_item(batt)

    # Modify the egg template entry
    with table_data.edit_record(TemplateTableRecord, 5) as record:
        record.index = itemtypes.get_encoded_item(Item.EGG)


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
    new_table = rom.reserve(len(table_data), name="Item Template Table")
    new_table.write(bytes(table_data))

    # Update ROM pointers to use the new table location
    # The only place that appears to read this table is the init routine.
    init_write_addrs = range(0x81B451, 0x81B478, 7)
    for idx, patch_addr in enumerate(init_write_addrs):
        read_addr = rom.to_cpu_addr(new_table.address) + (idx * 2)
        patch: Routine = [inst.LDA(read_addr, am.LNG_X)]
        rom.write_raw(rom.from_cpu_addr(patch_addr), assemble.assemble(patch))


def apply_item_table_patch(rom: JPRom):
    """
    Apply the patch to modify/update the entity and template tables.
    """
    # Register a symbol for the outdoor entity table
    # 431 entries, 7 bytes each
    _ = rom.symbols.register_symbol("Outdoor Entity Table", 0x00BA6F, 431 * 7)

    _relocate_item_template_table(rom)
    _add_new_item_templates(rom)
    _patch_outdoor_battery_and_id_pickup(rom)
    _patch_outdoor_egg_pickup(rom)
    _add_indoor_item_tables(rom)
    _patch_indoor_battery_pickup(rom)
    _patch_indoor_id_card_pickup(rom)
