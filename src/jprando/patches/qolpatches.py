from jprando.asm import assemble
from jprando.asm import instructions as inst
from jprando.options.options import QoLFlags
from jprando.patches import Routine
from jprando.rom import memory as mem
from jprando.rom.jprom import JPRom

am = inst.AddressingMode


def _patch_health_regen(rom: JPRom, qol_flags: QoLFlags) -> None:
    """
    Patch in automatic health regen over time.

    Hook into the routine that charges the cattle prod and jump
    to a subroutine that decrements the damage counter.

    NOTE: Full charge in buildings is 0x20, but only 0x1F on the overworld.
          This applies the same patch for both, and caps charge at 0x1F
    """
    if not qol_flags.passive_health_regen:
        return

    health_regen_tick = 0x02

    jump_rom_addr_ow = 0x32D3
    jump_rom_addr_inside = 0x7CCA

    routine: Routine = [
        inst.LDA(mem.DAMAGE_TAKEN_ADDR, am.LNG),
        inst.BEQ("health_regen_end"),  # Health is already full
        inst.CMP(health_regen_tick, am.IMM16),
        inst.BCC("top_off_health"),  # Health missing is less than a full tick
        inst.SEC(),
        inst.SBC(health_regen_tick, am.IMM16),
        inst.STA(mem.DAMAGE_TAKEN_ADDR, am.LNG),
        inst.BRA("health_regen_end"),
        "top_off_health",
        inst.LDA(0x00, am.IMM16),
        inst.STA(mem.DAMAGE_TAKEN_ADDR, am.LNG),
        "health_regen_end",
        # Handle cattle prod recharge that we wiped out with the patch
        inst.LDA(mem.CATTLE_PROD_CHARGE_ADDR, am.LNG),
        inst.CMP(0x1F, am.IMM16),
        inst.BCS("done"),
        inst.INC(mode=am.NO_ARG),
        inst.STA(mem.CATTLE_PROD_CHARGE_ADDR, am.LNG),
        "done",
        inst.RTL(),
    ]

    # Write the assembled function to the ROM
    snippet = assemble.ASMSnippet(routine)
    assembled_bytes = snippet.to_bytes()

    patch_addr = rom.reserve(len(assembled_bytes))
    cpu_addr = rom.to_cpu_addr(patch_addr)
    rom.write(patch_addr, assembled_bytes)

    # Patch the original routines to call the new function
    jump_patch: Routine = [
        inst.JSL(cpu_addr, am.LNG),
    ]

    jump_snippet = assemble.ASMSnippet(jump_patch)

    # Overworld patch
    rom.write_patch_with_padding(jump_rom_addr_ow, jump_rom_addr_ow + 11, jump_snippet.to_bytes())

    # Inside buildings
    rom.write_patch_with_padding(jump_rom_addr_inside, jump_rom_addr_inside + 23, jump_snippet.to_bytes())


def _patch_infinite_cattle_prod(rom: JPRom, qol_flags: QoLFlags) -> None:
    if not qol_flags.infinite_cattle_prod:
        return

    nop3 = bytes([0xEA] * 3)
    rom.write(0x327E, nop3)  # overworld
    rom.write(0x10BCD6, nop3)  # inside buildings


def _patch_infinite_ammo(rom: JPRom, qol_flags: QoLFlags) -> None:
    """
    Patch to grant the player infinite ammo.
    """
    if not qol_flags.infinite_ammo:
        return

    nop3 = bytes([0xEA] * 3)

    # primary weapon
    rom.write(0x2F99, nop3)  # overworld
    # in buildings
    rom.write(0x10AF2B, nop3)  # Tranq darts
    rom.write(0x10AEA3, nop3)  # Shotgun
    rom.write(0x10AFC1, nop3)  # Rockets

    # Secondary weapon
    # Overworld
    rom.write(0x3053, nop3)  # Bolas
    rom.write(0x3156, nop3)  # Gas canisters
    # in buildings
    rom.write(0x10AB84, nop3)  # Bolas
    rom.write(0x10A85E, nop3)  # Gas canisters


def _patch_gates_open_together(rom: JPRom, qol_flags: QoLFlags) -> None:
    """
    When one gate is opened, all gates are opened
    """
    if not qol_flags.linked_gates:
        return

    nop3 = bytes([0xEA] * 3)
    # NOP the LDA #$0000 in each routine that closes the gate
    rom.write(0x132A80, nop3)  # Gate 1 routine
    rom.write(0x132A93, nop3)  # Gate 2 routine
    rom.write(0x132AA6, nop3)  # Gate 3 routine


def _patch_life_counter(rom: JPRom, qol_flags: QoLFlags) -> None:
    """
    Handle patching the code that decrements the counter of lives remaining.

    Account for both the infinite lives patch as well as special handling for
    the start + sel warp mechanics so they don't consume a life.

    -- From the outdoor code that runs after the player dies and starts
    -- back on the overworld map
    -- Processor set to 16 bit mode
    8180C1  A9 1F 00       LDA #$001F
    8180C4  8D 9F 02       STA $029F
    8180C7  8D 93 03       STA $0393
    8180CA  9C EB 02       STZ $02EB
    8180CD  CE A3 02       DEC $02A3   -- Decrement lives remaining
    8180D0  10 1D          BPL $8180EF
    """
    if qol_flags.infinite_lives:
        # Infinite lives is the simple case.
        # We can just NOP out the DEC at 0x8180CD
        nop3 = bytes([0xEA] * 3)
        rom.write(rom.from_cpu_addr(0x8180CD), nop3)
    elif qol_flags.warp_home:
        # Warp home means we need a new subroutine to skip the death on a warp.
        routine: Routine = [
            # Put back the stuff we replaced to make room for the routine
            inst.LDA(0x0000, am.IMM16),
            inst.STA(mem.DAMAGE_TAKEN_ADDR, am.LNG),
            # If the warp flag is set high, skip
            inst.LDA(mem.CUSTOM_FLAGS_ADDR, am.LNG),
            inst.BIT(mem.CUSTOM_FLAG_WARP_BIT, am.IMM16),
            inst.BEQ("done"),  # Flag not set, decrement a life
            inst.DEC(0x7E02A3, am.LNG),
            "done",
            # Unset the warp bit
            inst.LDA(mem.CUSTOM_FLAGS_ADDR, am.LNG),
            inst.ORA((~mem.CUSTOM_FLAG_WARP_BIT) & 0xFFFF, am.IMM16),
            inst.STA(mem.CUSTOM_FLAGS_ADDR, am.LNG),
            inst.RTL(),
        ]

        # Install the patch
        assembled = assemble.assemble(routine)
        addr = rom.reserve(len(assembled), name="Patch: Handle Warp Loading")
        rom.write(addr, assembled)

        # Overwrite the STZ and DEC (6 bytes) for our 4 byte JSL.
        # Padd the extra 2 bytes with NOPs.
        hook_addr = rom.from_cpu_addr(0x8180CA)
        hook: Routine = [inst.JSL(rom.to_cpu_addr(addr), am.LNG)]
        rom.write_patch_with_padding(hook_addr, hook_addr + 6, assemble.assemble(hook))


def _patch_start_sel_warp(rom: JPRom, qol_flags: QoLFlags) -> None:
    """
    Patch in a controller handling routine to let the player warp
    back to the park gates or outside of a building when holding start
    and pressing select.

    When on the overworld map this will warp the player back to the
    starting position at the park gates.  When used in a building,
    this will warp the player outside to the building entrance.

    -- From the game's outdoor main loop
    8183B3  A9 02          LDA #$02
    8183B5  C2 20          REP #$20
    8183B7  22 59 9B 83    JSL $839B59
    8183BB  22 DA 9A 83    JSL $839ADA
    8183BF  22 D9 A3 80    JSL $80A3D9 -- Hook here. (ROM addr 0x83BF)
                                       -- Most controller handling happens in this function
    8183C3  22 58 B3 80    JSL $80B358
    8183C7  22 BB A1 83    JSL $83A1BB
    8183CB  22 E8 F7 80    JSL $80F7E8
    """
    if not qol_flags.warp_home:
        return

    # Check the current raw state of the controller to see if start is pressed
    # then check the new button mask to see if select is pressed
    routine: Routine = [
        # Call the bit we're replacing with the hook
        inst.JSL(0x80A3D9, am.LNG),
        # Check if start is being pressed
        inst.LDA(0x7E0AEF, am.LNG),
        inst.AND(0x1000, am.IMM16),
        inst.BEQ("done"),
        # Start is being pressed, now check for select
        inst.LDA(0x7E0AF1, am.LNG),
        inst.AND(0x2000, am.IMM16),
        inst.BEQ("done"),
        # start + select are being pressed, warp the player
        # Load the coordinates for the park gates
        # x = 0x0805, y = 0925
        inst.LDA(0x0805, am.IMM16),
        inst.STA(0x7E0E35, am.LNG),
        inst.LDA(0x0925, am.IMM16),
        inst.STA(0x7E0E37, am.LNG),
        # Load the drowning animation. The player will sink into the map
        # before warping back to the park gates.
        inst.LDA(0x0286, am.IMM16),
        inst.STA(0x7E4B9A, am.LNG),
        # Set our cursom warp flag so the player doesn't lose a life on map reload
        inst.LDA(mem.CUSTOM_FLAGS_ADDR, am.LNG),
        inst.ORA(mem.CUSTOM_FLAG_WARP_BIT, am.IMM16),
        inst.STA(mem.CUSTOM_FLAGS_ADDR, am.LNG),
        "done",
        inst.RTL(),
    ]

    # NOTE: Pause is eating our input, so the player has to pause the game first to
    #       execute the warp feature.  Re-evaluate the hook placement.
    assembled = assemble.assemble(routine)
    addr = rom.reserve(len(assembled), name="Patch: Start-Sel Warp - Overworld")
    rom.write(addr, assembled)

    hook: Routine = [
        inst.JSL(rom.to_cpu_addr(addr), am.LNG),
    ]
    rom.write(rom.from_cpu_addr(0x8183BF), assemble.assemble(hook))


def apply_qol_patches(rom: JPRom, qol_flags: QoLFlags) -> None:
    """
    Top level function to apply quality of life patches based on chosen settings.
    """
    _patch_health_regen(rom, qol_flags)
    _patch_life_counter(rom, qol_flags)
    _patch_infinite_cattle_prod(rom, qol_flags)
    _patch_infinite_ammo(rom, qol_flags)
    _patch_gates_open_together(rom, qol_flags)
    _patch_start_sel_warp(rom, qol_flags)
