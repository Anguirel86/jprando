from random import Random

from jprando.jpmap import entrancerando, jpmap
from jprando.options import options
from jprando.patches import basepatch, qolpatches
from jprando.rom import jprom


class JPRandoException(Exception):
    pass


def patch_rom(flags: options.JPFlags, rom: jprom.JPRom, rng: Random):
    """
    Apply the requested patches to the provided JP ROM.

    This is the top level function of the randomizer.
    """
    basepatch.apply_ap_base_patch(rom, b"", flags.eggs_required)
    _apply_qol_patches(flags.qol_flags, rom)

    if flags.entrance_rando:
        _apply_entrance_rando(rom, rng)


def _apply_qol_patches(qol_flags: options.QoLFlags, rom: jprom.JPRom):
    """
    Apply the requested quality of life patches.
    """
    if qol_flags.passive_health_regen:
        qolpatches.patch_health_regen(rom)
    if qol_flags.infinite_lives:
        qolpatches.patch_infinite_lives(rom)
    if qol_flags.infinite_cattle_prod:
        qolpatches.patch_infinite_cattle_prod(rom)
    if qol_flags.infinite_ammo:
        qolpatches.patch_infinite_ammo(rom)
    if qol_flags.linked_gates:
        qolpatches.patch_gates_open_together(rom)
    if qol_flags.warp_home:
        qolpatches.patch_start_sel_warp(rom)


def _apply_entrance_rando(rom: jprom.JPRom, rng: Random):
    """
    Randomize the map and apply entrance rando to the ROM.
    """
    map_data: jpmap.MapData = jpmap.get_default_map()
    if not jpmap.shuffle_map(map_data, rng):
        # TODO: Additional diagnostic data
        #       This should be rare to the point of near impossibility
        #       based on testing across hundreds of thousands of seeds
        raise JPRandoException("Map generation failed")
    entrancerando.apply_entrance_rando(rom, map_data)


def main():
    """
    Randomizer main function
    """
    # Parse user args
    parser = options.get_arg_parser()
    args = parser.parse_args()

    # Convert user args to internal flag types
    flags: options.JPFlags = options.JPFlags()
    options.to_flag_data(args, flags)

    # Validate input/output files
    if args.input_file is None:  # pyright: ignore[reportAny]
        raise options.OptionsException("You must supply an input ROM file via --input-file <path>")
    if args.output_file is None:  # pyright: ignore[reportAny]
        raise options.OptionsException("You must supply an output file via --output-file <path>")

    # Create seeded RNG
    if args.seed is not None:  # pyright: ignore[reportAny]
        rng = Random(args.seed)  # pyright: ignore[reportAny]
    else:
        rng = Random()

    print("Generating game...")
    rom = jprom.JPRom(args.input_file)  # pyright: ignore[reportAny]
    patch_rom(flags, rom, rng)
    print(f"Writing output ROM to {args.output_file}...")  # pyright: ignore[reportAny]
    rom.write_to_file(args.output_file)  # pyright: ignore[reportAny]
    print("Done. Welcome to Jurassic Park!")


if __name__ == "__main__":
    main()
