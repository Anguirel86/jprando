import csv
from collections.abc import Iterable
from typing import Protocol

from PIL import Image, ImageDraw, ImageFont

from jprando.rom.jprom import JPRom


class CSVWriter(Protocol):
    """Protocol for the csvwriter since it's built from a factory method."""

    def writerow(self, row: Iterable[object]) -> object: ...
    def writerows(self, rows: Iterable[Iterable[object]]) -> None: ...


#
# Utility script to dump the entity tables from the JP ROM.
# The entity tables define all of the objects on the world map.  Ammo, med kits,
# extra lives, enemies, etc.  This dumps the initialization tables from the
# ROM into a CSV file.
#


def _dump_template_table(rom: JPRom):
    """
    Dump out all of the entries in the template table to their own CSV file.
    """
    item_table_start = 0xBA6F
    template_table_start = rom.from_cpu_addr(0x81B5B3)
    with open("template_table.csv", mode="w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        # Header row
        writer.writerow(
            [
                "Idx",
                "Address",
                "template offset",
                "subfield1",
                "Count",
                "subfield3 (index?)",
                "subfield4",
                "Entity Type",
                "subfield6",
            ]
        )

        # Read the template table until we reach the start of the item table
        addr = template_table_start
        idx = 0
        while addr < item_table_start:
            property1 = f"0x{int.from_bytes(rom.read(addr, 2), byteorder='little'):04x}"
            count = f"0x{int.from_bytes(rom.read(addr + 2, 2), byteorder='little'):04x}"
            index = f"0x{int.from_bytes(rom.read(addr + 4, 2), byteorder='little'):04x}"
            property4 = f"0x{int.from_bytes(rom.read(addr + 6, 2), byteorder='little'):04x}"
            entity_type = f"0x{int.from_bytes(rom.read(addr + 8, 2), byteorder='little'):04x}"
            property6 = f"0x{int.from_bytes(rom.read(addr + 10, 2), byteorder='little'):04x}"

            writer.writerow(
                [
                    idx,
                    f"0x{addr:06x}",
                    f"0x{(addr - template_table_start):04x}",
                    property1,
                    count,
                    index,
                    property4,
                    entity_type,
                    property6,
                ]
            )
            addr += 12
            idx += 1


def _write_entity(
    idx: int,
    rom: JPRom,
    addr: int,
    writer: CSVWriter,
    img: Image.Image,
    draw: ImageDraw.ImageDraw,
    font: ImageFont.BaseImageFont,
) -> bool:
    """
    Write a data row to the CSV file
    """

    def get_word(cpu_addr: int) -> str:
        return hex(int.from_bytes(rom.read(rom.from_cpu_addr(cpu_addr), 2), byteorder="little"))

    # Read the next 7 byte entry from the ROM
    # This seems to represent the entity's position on the map
    data: bytes = rom.read(addr, 7)
    word1 = int.from_bytes(data[0:2], byteorder="little")
    word2 = int.from_bytes(data[2:4], byteorder="little")
    word3 = int.from_bytes(data[4:6], byteorder="little")
    word4 = int.from_bytes(data[6:], byteorder="little")

    # 0xFFFF is the table sentinel marking the end of the table.
    # We will read 5 bytes past the end of the table, but this is fine.
    # The table is pretty early in the ROM so we won't overrun the ROM end.
    if word1 == 0xFFFF:
        return False

    # Get the rest of the fields from the main table
    main_word_3 = hex(word3)
    x_coord = ((word2 & 0x00FF) << 4) + 4
    y_coord = (word2 & 0xFF00) >> 4
    elevation = hex(word4)

    # Get the fields from the sub-table
    # This seems to be a table contains template properties for each item type.
    # Multiple main entity table entries share an index into this table.
    # NOTE: Property 3 is possibly an optional index field.  It's used as a memory
    #       index when setting Hammon's ID card flag.  Still investigating other usage.
    property_table_idx = word1 & 0x3FFF
    property_table_base = 0x81B5B3
    property_table_addr = property_table_base + property_table_idx
    property1 = get_word(property_table_addr)
    count = get_word(property_table_addr + 2)
    property3 = get_word(property_table_addr + 4)
    property4 = get_word(property_table_addr + 6)
    entity_type = get_word(property_table_addr + 8)
    property6 = get_word(property_table_addr + 10)

    # Dump the CSV row
    _ = writer.writerow(
        [
            idx,
            f"0x{property_table_idx:04x}",
            hex(word1),
            entity_type,
            count,
            main_word_3,
            hex(x_coord),
            hex(x_coord),
            hex(y_coord),
            hex(y_coord),
            elevation,
            property1,
            property3,
            property4,
            property6,
        ]
    )

    # Quick and dirty, filter out common enemies that clutter the map.
    filter = [
        hex(0x04),  # Compy
        hex(0x06),  # Gallimimus
        hex(0x12),  # Raptor
        hex(0x1C),  # Dilophosaur
    ]
    if entity_type not in filter:
        # Add an annotation to the map
        # Scale coords to the correct map location
        x: int = int((x_coord / 4095) * img.width)
        y: int = int((y_coord / 4095) * img.height)
        draw.text((x, y), str(idx), fill="yellow", font=font, anchor="mm", stroke_width=2, stroke_fill="black")

    return True


def main():
    """
    Extract world entity data from the ROM, store it as a CSV and annotate a world map.
    """
    # Hard code ROM path.  This small utility doesn't warrant a full arg parser.
    rom = JPRom("./jp-usa.sfc")

    # Open up the map image so we can annotate it with entity indexes
    # Using the map retrieved from: https://vgmaps.de/maps/view?m=8998
    img = Image.open("./IslaNublar.png").convert("RGBA")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=16)

    # Start of the entity init table in ROM
    addr = 0xBA6F
    done = False
    idx: int = 0
    with open("entity_table.csv", mode="w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        # Header row
        writer.writerow(
            [
                "Idx",
                "subtable idx",
                "Raw Word1",
                "Entity Type",
                "Count",
                "main3",
                "X coord",
                "X init",
                "Y coord",
                "Y init",
                "elevation",
                "subfield1",
                "subfield3",
                "subfield4",
                "subfield6",
            ]
        )

        while not done:
            done = not _write_entity(idx, rom, addr, writer, img, draw, font)
            addr += 7
            idx += 1

        img.save("annotated_map.png")

    _dump_template_table(rom)


if __name__ == "__main__":
    main()
