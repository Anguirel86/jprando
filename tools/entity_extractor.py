import csv

from jprando.rom.jprom import JPRom

#
# Utility script to dump the entity tables from the JP ROM.
# The entity tables define all of the objects on the world map.  Ammo, med kits,
# extra lives, enemies, etc.  This dumps the initialization tables from the
# ROM into a CSV file.
#


def _write_csv_row(idx: int, rom: JPRom, addr: int, writer) -> bool:  # pyright: ignore[reportUnknownParameterType, reportMissingParameterType]
    """
    Write a data row to the CSV file
    """

    def get_word(cpu_addr: int) -> str:
        return hex(int.from_bytes(rom.read(rom.from_cpu_addr(cpu_addr), 2), byteorder="little"))

    # Read the next 7 byte entry from the ROM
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

    # Get the fields from the sub-table
    sub_table_idx = word1 & 0x3FFF
    sub_table_base = 0x81B5B3
    sub_table_addr = sub_table_base + sub_table_idx
    subfield1 = get_word(sub_table_addr)
    count = get_word(sub_table_addr + 2)
    subfield3 = get_word(sub_table_addr + 4)
    subfield4 = get_word(sub_table_addr + 6)
    entity_type = get_word(sub_table_addr + 8)
    subfield6 = get_word(sub_table_addr + 10)

    # Get the rest of the fields from the main table
    main_word_3 = hex(word3)
    x_coord = hex(((word2 & 0x00FF) << 4) + 4)
    y_coord = hex((word2 & 0xFF00) >> 4)
    main_word_4 = hex(word4)

    writer.writerow(  # pyright: ignore[reportUnknownMemberType]
        [
            idx,
            sub_table_idx,
            entity_type,
            count,
            x_coord,
            x_coord,
            y_coord,
            y_coord,
            subfield1,
            subfield3,
            subfield4,
            subfield6,
            main_word_3,
            main_word_4,
        ]
    )

    return True


def main():
    """
    Extract world entity data from the ROM and store it as a CSV.
    """
    # Hard code ROM address.  This small utility doesn't warrant a full arg parser.
    rom = JPRom("./jp-usa.sfc")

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
                "Entity Type",
                "Count",
                "X coord",
                "X init",
                "Y coord",
                "Y init",
                "subfield1",
                "subfield3",
                "subfield4",
                "subfield6",
                "main3",
                "main4",
            ]
        )

        while not done:
            done = not _write_csv_row(idx, rom, addr, writer)

            addr += 7
            idx += 1


if __name__ == "__main__":
    main()
