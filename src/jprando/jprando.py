from jprando.options import options
from jprando.patches import basepatch, qolpatches
from jprando.rom import jprom


def patch_rom(flags: options.JPFlags, rom: jprom.JPRom):
    """
    Apply the requested patches to the provided JP ROM.

    This is the top level function of the randomizer.
    """
    basepatch.apply_ap_base_patch(rom, b"", flags.eggs_required)
    _apply_qol_patches(flags.qol_flags, rom)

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


def main():
    """
    Test main
    """
    parser = options.get_arg_parser()
    args = parser.parse_args()

    flags: options.JPFlags = options.JPFlags()
    options.to_flag_data(args, flags)

    rom = jprom.JPRom("./jp-usa.sfc")
    patch_rom(flags, rom)
    rom.write_to_file("./jp-mod.sfc")

    #map_data: jpmap.MapData = jpmap.get_default_map()
    #rng = random.Random()
    #jpmap.shuffle_map(map_data, rng)
    #entrancerando.apply_entrance_rando(rom, map_data)


if __name__ == "__main__":
    main()
