# World Entity Tables (Outdoors)

Jurassic Park uses a set of parallel arrays in WRAM to store the current position and status of all entities on the map. An entity's ID is the word index into these tables (`0x0000` to `0x03E6`, spaced by `0x3EA` bytes / 501 entries per array). There are 27 parallel arrays, with most initialized to `0x0000` (and two slot-tracking arrays initialized to `0xFFFF`).

| WRAM Address | Entry Size | Init Source / Value | Description / Notes |
| :--- | :--- | :--- | :--- |
| `0x7E2090` | 16-bit | ROM Entity Table `$81BA71` LSB (`<< 4 + 4`) | **Current X coordinate** (in pixels) |
| `0x7E247A` | 16-bit | ROM Entity Table `$81BA71` LSB (`<< 4 + 4`) | **Sub-pixel X fraction** (`0x7E247B` upper byte acts as an 8-bit fractional accumulator that carries into `0x7E2090` during movement; initialized to X coord) |
| `0x7E2864` | 16-bit | ROM Entity Table `$81BA71` MSB (`>> 4`) | **Current Y coordinate** (in pixels) |
| `0x7E2C4E` | 16-bit | ROM Entity Table `$81BA71` MSB (`>> 4`) | **Sub-pixel Y fraction** (`0x7E2C4F` upper byte acts as an 8-bit fractional accumulator that carries into `0x7E2864` during movement; initialized to Y coord) |
| `0x7E3038` | 16-bit | ROM Entity Template Table `$81B5BB` (`+8`) | **Entity type ID / AI jump table index** (even byte offset into `$80B2EA`; set to `0x0000` when collected/killed) |
| `0x7E3422` | 16-bit | ROM Entity Template Table `$81B5B9` (`+6`) | **Current animation frame / OAM attribute word** (low byte `& 0x00FF` indexes into `$80F6E0` for VRAM tile/palette; upper bits `& 0xFE00` hold priority `0x3000` and flip flags) |
| `0x7E380C` | 16-bit | ROM Entity Template Table `$81B5BD` (`+10`) | **Sprite render & footprint profile index** (even byte offset into OAM render jump table `$808DEA` and footprint/priority tables `$80A169`, `$80A183`, `$80F607`) |
| `0x7E3BF6` | 16-bit | ROM Entity Template Table `$81B5B5` (`+2`) | **Counts / quantities** *(Used for ammo pickups, maybe health)* |
| `0x7E3FE0` | 16-bit | ROM Entity Table `$81BA73` (`+4` word) | **Initial sprite / sub-type word** (copied into `0x7E3422`; for type `0x0010`, `& 0x01FF` branches between Health, 1-Up, and Hammond's ID card: `0x2A`, `0x2B`, `0x2C`) |
| `0x7E43CA` | 16-bit | ROM Entity Template Table `$81B5B7` (`+4`) | **Direct WRAM flag offset** (used as a direct byte offset from `$7E0000` to set collection flags, e.g. Hammond's ID card) |
| `0x7E47B4` | 16-bit | `0x0000` | ??? |
| `0x7E4B9E` | 16-bit | `0x0000` | ??? |
| `0x7E4F88` | 16-bit | `0x0000` | **Airborne / jump Z-height offset** (in pixels; subtracted from `0x7E2864` during screen-bounds checks and OAM Y positioning) |
| `0x7E5372` | 16-bit | ROM Entity Template Table `$81B5B3` (`+0`) | **Movement angle / direction index** (indexes into Cosine `$81A29C` and Sine `$81A35C` lookup tables) |
| `0x7E575C` | 16-bit | `0x0000` | **Movement speed / velocity magnitude** (16-bit signed value fed into Mode 7 hardware multiplier `M7A`) |
| `0x7E5B46` | 16-bit | `0x0000` | ??? |
| `0x7E5F30` | 16-bit | `0x0000` | ??? |
| `0x7E631A` | 16-bit | `0x0000` | ??? |
| `0x7E6704` | 16-bit | `0x0000` | ??? |
| `0x7E6AEE` | 16-bit | `0x0000` | ??? |
| `0x7E6ED8` | 16-bit | ROM Entity Table `$81BA75` LSB (`<< 8`) | **Elevation / layer height** (bits `11–14` / `0x7800` hold elevation tier compared against map tiles and indexed into `$80F9B5`; bit 15 / `0x8000` is a special override flag) |
| `0x7E72C2` | 16-bit | `0x0000` | ??? |
| `0x7E76AC` | 16-bit | `0xFFFF` | **Active onscreen sprite tracker 1** (stores `0x7E3422 & 0x00FF` while onscreen; reset to `0xFFFF` when offscreen/inactive) |
| `0x7E7A96` | 16-bit | `0x0000` | ??? |
| `0x7E7E80` | 16-bit | `0x0000` | ??? |
| `0x7E826A` | 16-bit | `0x0000` | ??? |
| `0x7E8654` | 16-bit | `0xFFFF` | **Active onscreen sprite tracker 2** (mirrors `0x7E76AC`: stores `0x7E3422 & 0x00FF` while onscreen, `0xFFFF` when offscreen) |

Tables appear to be 500 entries long with a sentinel at index 500 (501st entry), though the table is only populated with up to 487 elements. The remaining 13 entries (`0x03CE`–`0x03E6`) are dynamic entries used for things like player projectiles, particle effects, and the player entity (`0x03E6`).

During the outdoor main loop, the game loops over all entities and finds which ones are near the player. These are stored in a double-buffered table in RAM. The nearby entity tables are 64 entries (128 bytes) with 63 entries and a final `0xFFFF` sentinel.

## Other Key WRAM & Direct Page Addresses

| Address | Size / Type | Description / Notes |
| :--- | :--- | :--- |
| `0x7E0411` | 16-bit WRAM | Extra vertical Y-offset added to `0x7E0413` when sorting dynamic slot `0x03E6` (Player) |
| `0x7E0413` | 16-bit WRAM | Temporary elevation vertical Y-offset computed per entity during render sorting (`$80F864`) |
| `0x7E069F` | 32-byte Buffer | **OAM High Table buffer** (stores 9th X-coordinate bits and sprite size flags) |
| `0x7E09ED` | 16-bit Pointer | Pointer to the currently active nearby entity table (`0x09EF` or `0x0A6F`) |
| `0x7E09EF` | 128-byte Table | Start of nearby entity table 1 *(64 words / 128 bytes)* |
| `0x7E0A6F` | 128-byte Table | Start of nearby entity table 2 *(64 words / 128 bytes)* |
| `0x7E0AFB` | 16-bit WRAM | Camera top-left X coordinate (used to build the nearby-entity bounding box) |
| `0x7E0AFD` | 16-bit WRAM | Camera top-left Y coordinate (used to build the nearby-entity bounding box) |
| `0x7E0E2D` | 16-bit WRAM | **Player interaction / pickup state** (must equal `0xFFEC` for type `0x0010` pickups to collect) |
| `0x7E0E50` | 16-bit WRAM | Temporary bucket offset saved during the Y-sorted OAM render loop (`$80F8DB`) |
| `0x7E0E54` | Word Queue | **Y-sorted render queue** (quantized into 4-pixel vertical buckets `(ScreenY & 0xFFFC) * 2` for back-to-front OAM ordering) |
| `DP $1A–$1C` | 24-bit Pointer | Far pointer into Bank `$83` overworld map tile rows (`$80A1D1`) |
| `DP $34–$3A` | 4x 16-bit DP | Camera viewport bounds (`$34` Left, `$36` Right, `$38` Top, `$3A` Bottom) during culling; reused as tile-scan counters in `$80A19D` |
| `DP $4E` / `DP $50` | 2x 16-bit DP | Exact camera screen origin `(X, Y)` used to compute screen-relative sprite coordinates |
| `DP $52` | 16-bit DP | Calculated screen X coordinate (`-16` to `+255`) for the sprite currently being written to OAM |
| `DP $56` | 16-bit DP | Current sprite OAM attribute bits (`0x7E3422 & 0xFE00`: Palette, Priority, H/V Flip) |
| `DP $58` | 16-bit DP | Main 512-byte OAM buffer write pointer (increments by `4` bytes per sprite) |
| `DP $60–$66` | 4x 16-bit DP | Nearby entity bounding box (`Camera X - 256` to `+512`, `Camera Y - 128` to `+384`) |

## Key ROM Tables & Jump Tables

| ROM Address | Entry Size | Description / Notes |
| :--- | :--- | :--- |
| `$808DEA` | 16-bit Pointers | **Sprite Render Jump Table** (indexed by `0x7E380C`; dispatches to each entity's OAM/VRAM builder) |
| `$80A169` | 16-bit Words | **Footprint Y-Offset Table** (indexed by `0x7E380C`; pixel offset from entity origin to feet for elevation checks) |
| `$80A183` | 16-bit Words | **Footprint Tile Width Table** (indexed by `0x7E380C`; horizontal map tiles to scan; negative skips priority check) |
| `$80B2EA` | 16-bit Pointers | **Entity AI / Behavior Jump Table** (indexed by `0x7E3038`; e.g. `0x0010` → `$80B2FA` → `$80C2D8`) |
| `$80F041` / `$80F044` | 8-bit Tables | **OAM High Table Lookup Tables** (maps OAM buffer offset `X` to byte offset `$F041` and X-MSB bitmask `$F044`) |
| `$80F607` | 16-bit Words | **Render Sort Y-Offset Table** (indexed by `0x7E380C`; adjusts vertical sort bucket position in `0x7E0E54`) |
| `$80F6E0` | 16-bit Words | **Sprite Sub-Type → OAM Tile/Palette Table** (indexed by `(0x7E3422 & 0x00FF) * 2`; maps `0x2A`/`0x2B`/`0x2C` to SNES OAM tile # and palette) |
| `$80F9B5` | 16-bit Words | **Elevation Visual Y-Offset Table** (16 entries; maps elevation tier `0–15` to vertical screen pixel shift `0x7E0413`) |
| `$81A29C` / `$81A35C` | 8-bit Signed | **Cosine / Sine Lookup Tables** (spaced `0xC0` bytes apart; indexed by `0x7E5372`) |
| `$81B5B3` | 12-byte Struct | **ROM Entity Template Table** (populates `$5372`, `$3BF6`, `$43CA`, `$3422`, `$3038`, `$380C`) |
| `$81BA6F` | 7-byte Struct | **ROM Overworld Entity Placement Table** (populates template index, X/Y coords, `$3FE0`, and `$6ED8`) |
| `$83D197` | 16-bit Pointers | **Overworld Map Row Pointer Table** (used to read 16-bit map tile elevation bits `0x7800`) |

## Entity Value Table

Table of entity IDs (`0x7E3038`, used as a byte offset into `$80B2EA`). Some entities, like ammo and `0x0010` pickups, share an ID and are differentiated by `0x7E3FE0` (`+4` word in the ROM Overworld Entity Placement Table).

| Entity ID | Entity Name |
| :--- | :--- |
| `0x0000` | Inactive / Despawned *(Also stacked in top-left map corner as trigger points, e.g. falling rocks?)* |
| `0x0004` | Compsognathus |
| `0x0006` | Gallimimus |
| `0x0008` | ???? |
| `0x000A` | Raptor egg |
| `0x000C` | Primary ammo (Shotgun / Rocket / Tranq) |
| `0x000E` | Secondary ammo (Bolas / Gas) |
| `0x0010` | Health pack (`0x2A`), Extra life (`0x2B`), John Hammond ID card (`0x2C`) *(differentiated by `0x7E3FE0 & 0x01FF`)* |
| `0x0012` | Raptor |
| `0x001A` | Pachycephalosaurus |
| `0x001C` | Dilophosaur |
| `0x001E` | Giant dragonfly |
| `0x0020` | Falling rocks |
| `0x002C` | Sliding gate or bridge |
| `0x002E` | Game completion trigger (helipad) |
| `0x003E` | Rocket explosion |
| `0x0042` | Cattle prod 1 |
| `0x0044` | Cattle prod 2 |
| `0x0046` | Rocket / gas-canister smoke particles |
| `0x0048` | Gas canister smoke cloud |
| `0x004C` | Shotgun projectile |
| `0x004E` | Rocket projectile |
| `0x0050` | Tranq dart projectile |
| `0x0052` | Gas canister projectile |
| `0x0054` | Bolas primary ball |
| `0x0056` | Bolas secondary / tertiary balls |
| `0x005A` | Torches (6 on the main park gates) |

## Dynamic Entity Table

| Table Index | Entity ID Address | Role |
| :--- | :--- | :--- |
| 0x03CE | 0x7E3406 | Unknown (First table slot) |
| 0x03D2 | 0x7E340A | Player projectile slot 1 |
| 0x03D4 | 0x7E340C | Player projectile slot 2 |
| 0x03D6 | 0x7E340E | Player projectile slot 3 |
| 0x03D8 | 0x7E3410 | Player projectile slot 4 |
| 0x03DA | 0x7E3412 | Particle effect |
| 0x03DC | 0x7E3414 | Particle effect |
| 0x03DE | 0x7E3416 | Particle effect |
| 0x03E0 | 0x7E3418 | Particle effect |
| 0x03E2 | 0x7E341A | Particle effect |
| 0x03E4 | 0x7E341C | Particle effect |
| 0x03E6 | 0x7E341E | Player entity slot (CPY #$03E6 in $80F877) |

The rocket will always use projectile slot 4. Bolas and cattle prod use slots 1-3. Shotgun can use all 4. If there are not enough slots open for the weapon, it cannot be fired until the slots are free. Tranq darts are the same as the shotgun.

The particle effects are for things like the rocket smoke trail or the gas canister clouds. Gas canister uses all 6, rocket uses the last 3.


## Check for nearby entities

This routine runs in the main loop and populates a list of nearby entities.

```
--------sub start--------
81B4EE  C2 30          REP #$30
-- Create a bounding box around the player
-- 256 pixels on either side in the X direction
-- 128 Pixels in the Y direction
81B4F0  AD FB 0A       LDA $0AFB     -- Load camera top-left X coord
81B4F3  38             SEC
81B4F4  E9 00 01       SBC #$0100    -- Subtract 0x100 (256) pixels
81B4F7  10 03          BPL $81B4FC
81B4F9  A9 00 00       LDA #$0000    -- Clamp to 0 if underflow
81B4FC  85 60          STA $60       -- Store to 0x7E0060 in WRAM
81B4FE  AD FB 0A       LDA $0AFB     -- Load camera top-left X again
81B501  18             CLC
81B502  69 00 02       ADC #$0200    -- Add 512 pixels (256 screen width + 256 more)
81B505  85 62          STA $62       -- Store to 0x7E0062 in WRAM
81B507  AD FD 0A       LDA $0AFD     -- Now do it again with Y
81B50A  38             SEC
81B50B  E9 80 00       SBC #$0080    -- 128 pixels this time
81B50E  10 03          BPL $81B513
81B510  A9 00 00       LDA #$0000
81B513  85 64          STA $64
81B515  AD FD 0A       LDA $0AFD
81B518  18             CLC
81B519  69 80 01       ADC #$0180
81B51C  85 66          STA $66
-- We're done drawing the bounding box
-- Now figure out which nearby entity table to load
81B51E  A0 EF 09       LDY #$09EF
81B521  CC ED 09       CPY $09ED      -- Check if 0x09EF is the current table
81B524  D0 03          BNE $81B529
81B526  A0 6F 0A       LDY #$0A6F     -- If is is, swap to 0x0A6F (buffer swap)
81B529  5A             PHY            -- Push table address to stack
-- Populate the first 13 table entries with data with hard coded values starting from 0x03CE
-- These seem to be projectiles from player weapons. See entity tables above.
81B52A  A2 CE 03       LDX #$03CE
81B52D  96 00          STX $00,Y
81B52F  C8             INY
81B530  C8             INY
81B531  E8             INX
81B532  E8             INX
81B533  E0 E8 03       CPX #$03E8
81B536  D0 F5          BNE $81B52D
-- Loop backwards through the tables of world entities
-- If any are within the player bounding box window, load them
-- into the nearby entity table.
81B538  A2 CC 03       LDX #$03CC     -- Start at the end of the table
81B53B  BF 90 20 7E    LDA $7E2090,X  -- Load X coord, compare against bounding box
81B53F  C5 60          CMP $60
81B541  90 2B          BCC $81B56E
81B543  C5 62          CMP $62
81B545  B0 27          BCS $81B56E
81B547  BF 64 28 7E    LDA $7E2864,X  -- Load Y coord, compare against bounding box
81B54B  C5 64          CMP $64
81B54D  90 1F          BCC $81B56E
81B54F  C5 66          CMP $66
81B551  B0 1B          BCS $81B56E
81B553  BF 38 30 7E    LDA $7E3038,X  -- Load the entity type (ID)
81B557  F0 15          BEQ $81B56E    -- Check if it's 0. If so, item already picked up,
                                      -- enemy dead, etc. Nothing to do.
                                      -- Don't store the value in the table.
81B559  8A             TXA            -- Swap the index to accumulator
81B55A  99 00 00       STA $0000,Y    -- Store the value in the nearby entity table
81B55D  C8             INY            -- increment nearby entity index
81B55E  C8             INY
81B55F  CA             DEX            -- Bump the global entity table index down
81B560  CA             DEX
81B561  10 D8          BPL $81B53B    -- Loop!
-- Loop is finished.
-- Store 0xFFFF as a sentinel value at the end of the table
81B563  A9 FF FF       LDA #$FFFF
81B566  99 00 00       STA $0000,Y
81B569  68             PLA           -- Pull the table pointer from stack to A
81B56A  8D ED 09       STA $09ED     -- Store the pointer to the current nearby entity table
81B56D  6B             RTL
----------------
```


## Initialize entity tables from ROM on game start

Code to populate the tables from ROM on game init.
Each entry in the source ROM table seems to be 7 bytes.
This is the entry point.
```
--------sub start--------
81B3CF  C2 30          REP #$30
81B3D1  A0 00 00       LDY #$0000      -- RAM table index
81B3D4  A2 00 00       LDX #$0000      -- ROM table index
81B3D7  BF 6F BA 81    LDA $81BA6F,X   -- Load the first word from the ROM table entry
81B3DB  C9 FF FF       CMP #$FFFF      -- Check for end of table sentinel
81B3DE  D0 01          BNE $81B3E1
81B3E0  6B             RTL
----------------
81B3E1  20 4C B4       JSR $B44C       -- Jump to the routine to populate this entity
81B3E4  80 F1          BRA $81B3D7     -- Loop
```

This is the code that loads the tables.
``` 
--------sub start--------
81B44C  DA             PHX             -- Push current ROM table index to the stack
81B44D  29 FF 3F       AND #$3FFF      -- Chop the top 2 bits off of A
81B450  AA             TAX             -- Transfer A to X
                                       -- This is the new index into the subsequent ROM tables

                                       -- Entity properties seem to be stored together in the ROM
                                       -- but are split into parallel arrays in WRAM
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
81B47B  FA             PLX             -- Pull ROM index back off the stack
81B47C  BF 73 BA 81    LDA $81BA73,X   -- Grab the 3rd word from the ROM table entry
81B480  99 E0 3F       STA $3FE0,Y     -- Store to another WRAM table
81B483  BF 71 BA 81    LDA $81BA71,X   -- Grab the 2nd word from the ROM table entry
81B487  29 FF 00       AND #$00FF      -- Isolate the LSB
81B48A  0A             ASL
81B48B  0A             ASL
81B48C  0A             ASL
81B48D  0A             ASL             -- Shift left by 4
81B48E  18             CLC
81B48F  69 04 00       ADC #$0004      -- Add 4 (Shift entity position to mid-tile?)
81B492  99 90 20       STA $2090,Y     -- Store to the entity X coord table at index Y
81B495  99 7A 24       STA $247A,Y     -- Unsure? Maybe a table of initial values?
                                       -- 2090 is used for later nearby entity checks
81B498  BF 71 BA 81    LDA $81BA71,X   -- Load the 2nd word again
81B49C  29 00 FF       AND #$FF00      -- Grab the MSB this time
81B49F  4A             LSR
81B4A0  4A             LSR
81B4A1  4A             LSR
81B4A2  4A             LSR             -- Shift right by 4
81B4A3  99 64 28       STA $2864,Y     -- Store to the entity Y coord table at index Y
81B4A6  99 4E 2C       STA $2C4E,Y     -- Same as above
81B4A9  BF 75 BA 81    LDA $81BA75,X   -- Grab the 4th word from the ROM table entry
81B4AD  EB             XBA             -- Byte swap.  Since entries are only 7 bytes we 
                                       -- don't need the 8th byte.
81B4AE  29 00 FF       AND #$FF00      -- Chop off LSB (MSB from before swap)
81B4B1  99 D8 6E       STA $6ED8,Y     -- Store to elevation table
81B4B4  A9 00 00       LDA #$0000      -- Set a bunch of other table entries to 0
81B4B7  99 B4 47       STA $47B4,Y
81B4BA  99 9E 4B       STA $4B9E,Y
81B4BD  99 88 4F       STA $4F88,Y
81B4C0  99 5C 57       STA $575C,Y
81B4C3  99 46 5B       STA $5B46,Y
81B4C6  99 30 5F       STA $5F30,Y
81B4C9  99 1A 63       STA $631A,Y
81B4CC  99 04 67       STA $6704,Y
81B4CF  99 EE 6A       STA $6AEE,Y
81B4D2  99 C2 72       STA $72C2,Y
81B4D5  99 96 7A       STA $7A96,Y
81B4D8  99 80 7E       STA $7E80,Y
81B4DB  99 6A 82       STA $826A,Y
81B4DE  3A             DEC             -- accum -1 (now 0xFFFF)
81B4DF  99 AC 76       STA $76AC,Y     -- Store 0xFFFF to a couple more WRAM tables
81B4E2  99 54 86       STA $8654,Y
81B4E5  8A             TXA   
81B4E6  18             CLC
81B4E7  69 07 00       ADC #$0007      -- Bump to next table entry
81B4EA  AA             TAX             -- Shift index back to X for the next round
81B4EB  C8             INY
81B4EC  C8             INY             -- Bump WRAM table index to the next word
81B4ED  60             RTS             -- Return to continue the loop
----------------
```

## Entity behavior handler

Entity behavior handler for item type 0x10 (ID cards, extra lives, med kits):
Runs when this entity is in the nearby table.
```
--------sub start--------
80C2D8  BB             TYX              -- Transfer entity world index from Y to X
80C2D9  BD E0 3F       LDA $3FE0,X      -- Load initial sprite/animation word ($81BA73)
80C2DC  9D 22 34       STA $3422,X      -- Copy to current animation/sprite frame ($7E3422)
80C2DF  20 16 EF       JSR $EF16        -- Check collision with player (Carry Set = colliding)
80C2E2  90 23          BCC $80C307      -- If not touching player, exit
80C2E4  AD 2D 0E       LDA $0E2D        -- Check player/interaction state at $0E2D
80C2E7  C9 EC FF       CMP #$FFEC       -- Must equal $FFEC to collect
80C2EA  D0 1B          BNE $80C307      -- If not $FFEC, exit
80C2EC  9C 2D 0E       STZ $0E2D        -- Clear $0E2D state
80C2EF  9E 38 30       STZ $3038,X      -- Zero out Entity Type ID ($7E3038) to despawn item
80C2F2  BD E0 3F       LDA $3FE0,X      -- Reload sprite/subtype word ($7E3FE0)
80C2F5  29 FF 01       AND #$01FF       -- Mask lower 9 bits to isolate item sprite/subtype ID
80C2F8  C9 2A 00       CMP #$002A       -- Subtype $002A (Health)
80C2FB  F0 0B          BEQ $80C308
80C2FD  C9 2C 00       CMP #$002C       -- Subtype $002C (1-Up)
80C300  F0 11          BEQ $80C313
80C302  C9 2B 00       CMP #$002B       -- Subtype $002B (ID Card)
80C305  F0 17          BEQ $80C31E
80C307  60             RTS
----------------
```
