import random
import sys

from jprando.items import itemwriter
from jprando.items.itemfill import AssumedItemFill
from jprando.jpmap import entrancewriter, jpmap
from jprando.options import options
from jprando.patches import basepatch, qolpatches
from jprando.rom import jprom


class JPRandoException(Exception):
    pass


def patch_rom(flags: options.JPFlags, rom: jprom.JPRom, rng: random.Random, seed: str | int) -> None:
    """
    Apply the requested patches to the provided JP ROM.

    This is the top level function of the randomizer.
    """
    basepatch.apply_ap_base_patch(rom, b"", flags.eggs_required)
    qolpatches.apply_qol_patches(rom, flags.qol_flags)
    # TODO: Under test - May eventually move to base patch?
    itemwriter.apply_item_table_patch(rom)

    map_data: jpmap.MapData = jpmap.get_default_map()
    if flags.entrance_rando:
        if not jpmap.shuffle_map(map_data, rng):
            # TODO: Additional diagnostic data
            #       This should be rare to the point of near impossibility
            #       based on testing across hundreds of thousands of shuffle attempts
            raise JPRandoException("Map generation failed")
        entrancewriter.apply_entrance_rando(rom, map_data)

    # Shuffle items and handle placement
    fill = AssumedItemFill()
    if not fill.place_items(rng, map_data):
        raise JPRandoException("Item placement failed")
    itemwriter.write_treasures(rom, map_data.treasure_map)
    _write_spoiler_file(seed, map_data)


def _write_spoiler_file(seed: str | int, map_data: jpmap.MapData) -> None:
    """
    Write a spoiler log for this seed.

    Quick and dirty for testing - Clean this up later
    """
    with open("./spoiler_log.txt", "w") as file:
        _ = file.write(f"seed: {seed}\n\n")
        # Write item locations
        _ = file.write("Item Placement:\n")
        for loc, treasure in map_data.treasure_map.items():
            _ = file.write(f"{loc:<30}: {treasure}\n")

        entrancewriter.write_entrance_spoilers(file, map_data)


def generate(args: options.CLIArgs, flags: options.JPFlags) -> None:
    """
    Generate a randomized game from the given args/options.
    """
    # Validate input/output files
    if args.input_file is None:
        raise options.OptionsException("You must supply an input ROM file via --input-file <path>")
    if args.output_file is None:
        raise options.OptionsException("You must supply an output file via --output-file <path>")

    # Create seeded RNG
    if args.seed is not None:
        seed = args.seed
        rng = random.Random(seed)
    else:
        seed = random.getrandbits(64)
        rng = random.Random(seed)

    print("Generating game...")
    rom = jprom.JPRom(args.input_file)
    patch_rom(flags, rom, rng, seed)
    print(f"Writing output ROM to {args.output_file}...")
    rom.write_to_file(args.output_file)
    print("Done. Welcome to Jurassic Park!")


def main() -> None:
    """
    Randomizer main function
    """
    if len(sys.argv) == 1:
        # No args provided - launch the GUI
        from jprando.gui import JPRandoGUI

        app = JPRandoGUI(generate)
        app.mainloop()
    else:
        # Parse user args
        cli_args, flags = options.parse_cli_args()
        generate(cli_args, flags)


if __name__ == "__main__":
    main()
