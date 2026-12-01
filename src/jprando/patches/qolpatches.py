from jprando.asm import assemble
from jprando.asm import instructions as inst
from jprando.rom import memory as mem
from jprando.rom.jprom import JPRom

am = inst.AddressingMode

def patch_health_regen(rom: JPRom):
    """
    Patch in automatic health regen over time.

    Hook into the routine that charges the cattle prod and jump
    to a subroutine that decrements the damage counter.

    NOTE: Full charge in buildings is 0x20, but only 0x1F on the overworld.
          This applies the same patch for both, and caps charge at 0x1F
    """
    health_regen_tick = 0x02

    jump_rom_addr_ow = 0x32D3
    jump_rom_addr_inside = 0x7CCA

    routine: assemble.ASMList = [
        inst.LDA(mem.DAMAGE_TAKEN_ADDR, am.LNG),
        inst.CMP(0x0000, am.IMM16),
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
        inst.RTL()
    ]

    # Write the assembled function to the ROM
    snippet = assemble.ASMSnippet(routine)
    assembled_bytes = snippet.to_bytes()

    patch_addr = rom.reserve(len(assembled_bytes))
    cpu_addr = rom.to_cpu_addr(patch_addr)
    rom.write(patch_addr, assembled_bytes)

    # Patch the original routines to call the new function
    jump_patch: assemble.ASMList = [
        inst.JSL(cpu_addr, am.LNG),
    ]

    jump_snippet = assemble.ASMSnippet(jump_patch)

    # Overworld patch
    rom.write_patch_with_padding(
        jump_rom_addr_ow,
        jump_rom_addr_ow + 11,
        jump_snippet.to_bytes())

    # Inside buildings
    rom.write_patch_with_padding(
        jump_rom_addr_inside,
        jump_rom_addr_inside + 23,
        jump_snippet.to_bytes())

def patch_infinite_lives(rom: JPRom):
    nop3 = bytes([0xEA] * 3)
    rom.write(0x80CD, nop3)

def patch_infinite_cattle_prod(rom: JPRom):
    nop3 = bytes([0xEA] * 3)
    rom.write(0x327E, nop3)  # overworld
    rom.write(0x10BCD6, nop3)  # inside buildings

def patch_infinite_ammo(rom: JPRom):
    """
    Patch to grant the player infinite ammo.
    """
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

def patch_gates_open_together(rom: JPRom):
    """
    When one gate is opened, all gates are opened
    """
    nop3 = bytes([0xEA] * 3)
    # NOP the LDA #$0000 in each routine that closes the gate
    rom.write(0x132A80, nop3)  # Gate 1 routine
    rom.write(0x132A93, nop3)  # Gate 2 routine
    rom.write(0x132AA6, nop3)  # Gate 3 routine

def patch_start_sel_warp(rom: JPRom):
    """
    Patch in a controller handling routine to let the player warp
    back to the park gates or outside of a building when holding start
    and pressing select.

    When on the overworld map this will warp the player back to the
    starting position at the park gates.  When used in a building,
    this will warp the player outside to the building entrance.\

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
    # Check the current raw state of the controller to see if start is pressed
    # then check the new button mask to see if select is pressed
    routine: assemble.ASMList = [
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

        # TODO: This will cause a player to lose a life
        # Need to modify that code so it dosn't consume a life to warp.

        "done",
        inst.RTL(),
    ]

    assembled = assemble.assemble(routine)
    addr = rom.reserve(len(assembled))
    rom.write(addr, assembled)

    hook_addr: int = 0x83BF
    hook: assemble.ASMList = [
        inst.JSL(rom.to_cpu_addr(addr), am.LNG),
    ]
    rom.write(hook_addr, assemble.assemble(hook))
