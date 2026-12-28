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

    patch: Routine = [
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
    assembled_patch = assemble.assemble(patch)
    patch_writer = rom.reserve(len(assembled_patch), "QoL: Health Regen")
    patch_writer.write(assembled_patch)

    # Patch the original routines to call the new function
    hook: Routine = [
        inst.JSL(rom.to_cpu_addr(patch_writer.address), am.LNG),
    ]
    assembled_hook = assemble.assemble(hook)

    # Overworld patch
    rom.write_patch_with_padding(jump_rom_addr_ow, jump_rom_addr_ow + 11, assembled_hook)
    # Inside buildings
    rom.write_patch_with_padding(jump_rom_addr_inside, jump_rom_addr_inside + 23, assembled_hook)


def _patch_infinite_cattle_prod(rom: JPRom, qol_flags: QoLFlags) -> None:
    if not qol_flags.infinite_cattle_prod:
        return

    nop3 = bytes([0xEA] * 3)
    rom.write_raw(0x327E, nop3)  # overworld
    rom.write_raw(0x10BCD6, nop3)  # inside buildings


def _patch_infinite_ammo(rom: JPRom, qol_flags: QoLFlags) -> None:
    """
    Patch to grant the player infinite ammo.
    """
    if not qol_flags.infinite_ammo:
        return

    nop3 = bytes([0xEA] * 3)

    # primary weapon
    rom.write_raw(0x2F99, nop3)  # overworld
    # in buildings
    rom.write_raw(0x10AF2B, nop3)  # Tranq darts
    rom.write_raw(0x10AEA3, nop3)  # Shotgun
    rom.write_raw(0x10AFC1, nop3)  # Rockets

    # Secondary weapon
    # Overworld
    rom.write_raw(0x3053, nop3)  # Bolas
    rom.write_raw(0x3156, nop3)  # Gas canisters
    # in buildings
    rom.write_raw(0x10AB84, nop3)  # Bolas
    rom.write_raw(0x10A85E, nop3)  # Gas canisters


def _patch_gates_open_together(rom: JPRom, qol_flags: QoLFlags) -> None:
    """
    When one gate is opened, all gates are opened
    """
    if not qol_flags.linked_gates:
        return

    nop3 = bytes([0xEA] * 3)
    # NOP the LDA #$0000 in each routine that closes the gate
    rom.write_raw(0x132A80, nop3)  # Gate 1 routine
    rom.write_raw(0x132A93, nop3)  # Gate 2 routine
    rom.write_raw(0x132AA6, nop3)  # Gate 3 routine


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
        # Swap out the DEC for a LDA 0x0001. This will always evaluate positive
        # and force the non game-over path.
        addr = rom.from_cpu_addr(0x8180CD)
        rom.write_patch_with_padding(addr, addr + 3, assemble.assemble([inst.LDA(0x0001, am.IMM16)]))
    elif qol_flags.warp_home:
        # Warp home means we need a new subroutine to skip the death on a warp.
        patch: Routine = [
            # Put back the stuff we replaced to make room for the routine
            inst.LDA(0x0000, am.IMM16),
            inst.STA(mem.DAMAGE_TAKEN_ADDR, am.LNG),
            # If the warp flag is set high, skip
            inst.LDA(mem.CUSTOM_FLAGS_ADDR, am.LNG),
            inst.BIT(mem.CUSTOM_FLAG_WARP_BIT, am.IMM16),
            inst.BNE("done"),
            # Flag not set, decrement a life
            # DEC doesn't have a LNG address mode, so use the accumulator
            inst.LDA(mem.LIVES_REMAINING, am.LNG),
            inst.DEC(mode=am.NO_ARG),
            inst.STA(mem.LIVES_REMAINING, am.LNG),
            "done",
            # Unset the warp bit
            inst.LDA(mem.CUSTOM_FLAGS_ADDR, am.LNG),
            inst.AND((~mem.CUSTOM_FLAG_WARP_BIT) & 0xFFFF, am.IMM16),
            inst.STA(mem.CUSTOM_FLAGS_ADDR, am.LNG),
            # Load the lives remaining so the original code we're jumping back to
            # behaves as expected
            inst.LDA(mem.LIVES_REMAINING, am.LNG),
            inst.RTL(),
        ]

        # Install the patch
        assembled_patch = assemble.assemble(patch)
        patch_writer = rom.reserve(len(assembled_patch), "Patch: Handle Warp Loading")
        patch_writer.write(assembled_patch)

        # Overwrite the STZ and DEC (6 bytes) for our 4 byte JSL.
        # Pad the extra 2 bytes with NOPs.
        hook_addr = rom.from_cpu_addr(0x8180CA)
        hook: Routine = [inst.JSL(rom.to_cpu_addr(patch_writer.address), am.LNG)]
        rom.write_patch_with_padding(hook_addr, hook_addr + 6, assemble.assemble(hook))


def _patch_start_sel_warp(rom: JPRom, qol_flags: QoLFlags) -> None:
    """
    Patch in a controller handling routine to let the player warp
    back to the park gates or outside of a building when holding start
    and pressing select.

    When on the overworld map this will warp the player back to the
    starting position at the park gates.  When used in a building,
    this will warp the player outside to the building entrance.

    NOTE: Home warp will only work on the player 1 controller.

    -- When the game is paused on the overworld, this is from the
    -- routine that looks for unpause.  No other input processing
    -- happens when paused.
    81844B  C2 30          REP #$30
    ------ Hook here for overworld warp
    81844D  AD F1 0A       LDA $0AF1   -- Load new button mask
    818450  29 00 10       AND #$1000  -- Check if start is newly pressed
    818453  F0 27          BEQ $81847C -- Jump over the unpause code
    ------ End hook
    818455  9C 1D 0B       STZ $0B1D   -- Start of unpause code


    -- When the game is paused in a building, this code runs regardless of
    -- pause state and checks for the select button.
    80FC96  C2 30          REP #$30
    ------ Hook here for indoor maps
    80FC98  AD 8B 02       LDA $028B
    80FC9B  F0 16          BEQ $80FCB3
    80FC9D  A5 18          LDA $18
    80FC9F  29 00 20       AND #$2000  -- Check the select button
    ------ End hook
    80FCA2  F0 0F          BEQ $80FCB3
    80FCA4  AD 7D 03       LDA $037D
    80FCA7  49 FF FF       EOR #$FFFF
    """
    if not qol_flags.warp_home:
        return

    # 0x7E0016 is the raw state of the controller.  Check that for the start button since
    # it will show up whether it is newly pressed or being held.
    # 0x7E0018 holds the newly pressed button mask. Check that for select so we only fire
    # the warp routine once on a fresh press.
    indoor_warp: Routine = [
        # Check for the start button
        inst.LDA(0x7E0016, am.LNG),
        inst.AND(0x1000, am.IMM16),
        inst.BEQ("no_warp"),
        # Check for the select button
        inst.LDA(0x7E0018, am.LNG),
        inst.AND(0x2000, am.IMM16),
        inst.BEQ("no_warp"),
        # Player pressed the warp button combination.  Set the warp flag and
        # force a player death (deal dark room damage).
        # The warp flag will prevent life loss when the map reloads.
        inst.LDA(mem.CUSTOM_FLAGS_ADDR, am.LNG),
        inst.ORA(mem.CUSTOM_FLAG_WARP_BIT, am.IMM16),
        inst.STA(mem.CUSTOM_FLAGS_ADDR, am.LNG),
        inst.LDA(0x0200, am.IMM16),
        inst.STA(mem.DAMAGE_TAKEN_ADDR, am.LNG),
        # Unset the pause flag
        inst.LDA(0x0000, am.IMM16),
        inst.STA(0x7E16C5, am.LNG),
        # Dummy out A so that the original callsite doesn't switch weapons
        inst.LDA(0x0000, am.IMM16),
        inst.BRA("done"),
        "no_warp",
        # This is basically what our patch replaces
        # Normally it only runs if the user has a primary weapon
        inst.LDA(0x7E028B, am.LNG),
        inst.BEQ("no_primary_weapon"),
        inst.LDA(0x7E0018, am.LNG),
        inst.AND(0x2000, am.IMM16),
        inst.BRA("done"),
        "no_primary_weapon",
        inst.JMP(0x80FCB3, am.LNG),
        "done",
        inst.JMP(0x80FCA2, am.LNG),
    ]

    indoor_warp_assembled = assemble.assemble(indoor_warp)
    patch_writer = rom.reserve(len(indoor_warp_assembled), name="Patch: Start-Sel Warp - Indoor")
    patch_writer.write(indoor_warp_assembled)

    indoor_hook_addr = rom.from_cpu_addr(0x80FC98)
    indoor_hook: Routine = [inst.JMP(rom.to_cpu_addr(patch_writer.address), am.LNG)]
    rom.write_patch_with_padding(indoor_hook_addr, indoor_hook_addr + 10, assemble.assemble(indoor_hook))

    # Check the current raw state of the controller to see if start is pressed
    # then check the new button mask to see if select is pressed.
    # Instead of a JSL patch, this will be handled with long jumps to better preserve
    # the branch structure of the original code we are hooking into.
    ow_warp: Routine = [
        # Check if start is being held
        inst.LDA(0x7E0AEF, am.LNG),
        inst.AND(0x1000, am.IMM16),
        inst.BEQ("no_warp"),
        # Start is being pressed, now check for a new select press
        inst.LDA(0x7E0AF1, am.LNG),
        inst.AND(0x2000, am.IMM16),
        inst.BEQ("no_warp"),
        # start + select are being pressed, warp the player
        # Load the coordinates for the park gates
        # NOTE: Elevation (z) also has to be reset to ground level otherwise the player
        #       can rewpawn with a bad elevation and softlock.
        # x = 0x0805, y = 0x0925, z = 0x0800
        inst.LDA(0x0800, am.IMM16),
        inst.STA(0x7E0E33, am.LNG),
        inst.LDA(0x0805, am.IMM16),
        inst.STA(0x7E0E35, am.LNG),
        inst.LDA(0x0925, am.IMM16),
        inst.STA(0x7E0E37, am.LNG),
        # Load the drowning animation. The player will sink into the map
        # before warping back to the park gates.
        inst.LDA(0x0286, am.IMM16),
        inst.STA(0x7E4B9A, am.LNG),
        # Set our custom warp flag so the player doesn't lose a life on map reload
        inst.LDA(mem.CUSTOM_FLAGS_ADDR, am.LNG),
        inst.ORA(mem.CUSTOM_FLAG_WARP_BIT, am.IMM16),
        inst.STA(mem.CUSTOM_FLAGS_ADDR, am.LNG),
        inst.BRA("unpause", am.REL_8),
        "no_warp",
        # Recreate the code we're replacing with the hook
        # Modified slightly to account for long jumps instead of branch
        inst.LDA(0x7E0AF1, am.LNG),
        inst.AND(0x1000, am.IMM16),
        inst.BEQ("still_paused"),  # Start not pressed
        "unpause",
        inst.JMP(0x818455, am.LNG),  # Jump to unpause code
        "still_paused",
        inst.JMP(0x81847C, am.LNG),
    ]

    ow_warp_assembled = assemble.assemble(ow_warp)
    patch_writer = rom.reserve(len(ow_warp_assembled), name="Patch: Start-Sel Warp - Overworld")
    patch_writer.write(ow_warp_assembled)

    ow_hook_addr = rom.from_cpu_addr(0x81844D)
    ow_hook: Routine = [
        inst.JMP(rom.to_cpu_addr(patch_writer.address), am.LNG),
    ]
    rom.write_patch_with_padding(ow_hook_addr, ow_hook_addr + 8, assemble.assemble(ow_hook))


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
