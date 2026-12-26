# Item Delivery

This document describes the mechanisms used for item delivery in JPRando.

## Item Delivery Pipeline

JPRando uses a unified item delivery pipeline across indoor and outdoor locations, for both standalone and multiworld seeds. Rather than sharing a single buffer that could suffer from race conditions between in-game pickups and incoming network items, the pipeline uses **two dedicated 8-bit mailbox addresses in WRAM**:

* **Local Mailbox (`LOCAL_ITEM_RCV_ADDR`):** Written by JPRando's indoor and outdoor pickup hooks whenever the player collects an item in-game.
* **Archipelago Mailbox (`AP_ITEM_RCV_ADDR`):** Written by the external Archipelago client when delivering items received from the multiworld server.

> [!NOTE]
> The AP Item is ultimately a placeholder and a no-op once it's in the item delivery pipeline.  It's used by the game to denote an item for a remote game and will mark the location collected when picked up, but does not actually deliver an item to the local player.

### Delivery Consumer (Main Loop)

JPRando injects a trampoline into both the **outdoor main loop** (`$81834E`, wrapping `JSL $81C63A`) and the **indoor main loop** (`$A48551`, wrapping `JSL $A48E68`) so the delivery routine executes once per game loop regardless of whether the player is outside or inside a building.

1. **Prioritized Mailbox Polling:**
   * **Check Local First:** The consumer reads `LOCAL_ITEM_RCV_ADDR` first. Because in-game pickups execute synchronously on a single frame without a retry queue, local items always take priority. If non-zero, the routine delivers the item, clears `LOCAL_ITEM_RCV_ADDR` to `0x00`, and returns immediately—leaving any pending Archipelago item to be processed on the very next frame.
   * **Check Archipelago Second:** If `LOCAL_ITEM_RCV_ADDR` is `0x00`, the consumer reads `AP_ITEM_RCV_ADDR`. Because the Archipelago client waits until this address reads `0x00` before sending the next queued item, delaying delivery by one frame is completely safe. If both mailboxes are `0x00`, the routine exits immediately.
2. **Dispatch by Routing ID:**
   * `0x01` (**Raptor Egg**): Decrements `EGG_CNT_ADDR`. When the counter reaches `0`, sets `ALL_EGGS_COLLECTED` (`$0289`) to `0xFFFF`.
   * `0x02` (**Nerve Gas**): Sets the `HAS_NERVE_GAS` bitmask on `NERVE_GAS_FLAG_ADDR`.
   * `0x10`–`0x18` (**ID Cards**): Masks the lower nibble (`& 0x0F`), doubles it for word alignment, and `ORA`s `HAS_ID_CARD` (`0xFF00`) into `ID_TABLE_BASE,X` (`$7E0253`).
   * `0x20`–`0x25` (**Batteries**): Masks the lower nibble (`& 0x0F`) and `ORA`s `HAS_BATT` (`0xF0`) into `BATT_TABLE_START,X` (`$7E1DE4`).
   * `0x30`–`0x32` (**Filler**): `0x30` resets `DAMAGE_TAKEN_ADDR` to `0x0000` (First Aid Kit); `0x31` adds `10` (`0x0A`) to `PRIMARY_WEAPON_AMMO`; `0x32` adds `10` (`0x0A`) to `SECONDARY_WEAPON_AMMO`.
   * `0x40`–`0x41` (**Traps**): `0x40` writes `0x60` to `SPIT_TRAP_ADDR` (`$7E03BE`, causing wander movement on the overworld); `0x41` adds `0x50` to `DAMAGE_TAKEN_ADDR` and sets `OW_FORCED_ANIMATION_PTR` to `0x0250` (electrocution animation).
3. **Acknowledge & Sync:**
   * **Local items:** Resets `LOCAL_ITEM_RCV_ADDR` to `0x00`.
   * **Archipelago items:** Increments `ITEM_CNT_ADDR` (keeping the multiworld received-item index strictly synced with the AP server) and resets `AP_ITEM_RCV_ADDR` to `0x00`.

### Encoded Items

Each item is "encoded" with a unique ID, where the top nibble is a routing ID and the bottom nibble is the actual item ID.  ex: Ellie Sattler's ID card would have an encoded item value of 0x11.

| Item | Routing ID |
| :---: | :---: |
| Items | 0x00 |
| ID Cards | 0x10 |
| Batteries | 0x20 |
| Filler | 0x30 |
| Trap | 0x40 |

| Item | Item ID | Encoded Value |
| :---: | :---: | :---: |
| **Items** | | |
| Raptor Egg | 0x01 | 0x01 |
| Nerve Gas | 0x02 | 0x02 |
| AP Item | TODO | TODO |
| **ID Cards** | | |
| John Hammond | 0x00 | 0x10 |
| Ellie Sattler | 0x01 | 0x11 |
| Robert Muldoon | 0x02 | 0x12 |
| Alan Grant | 0x03 | 0x13 |
| Donald Gennaro | 0x04 | 0x14 |
| Ray Arnold | 0x05 | 0x15 |
| Dennis Nedry | 0x06 | 0x16 |
| Henry Wu | 0x07 | 0x17 |
| Ian Malcolm | 0x08 | 0x18 |
| **Batteries** | | |
| North Utility Shed | 0x00 | 0x20 |
| Raptor Pen | 0x01 | 0x21 |
| Visitor Center | 0x02 | 0x22 |
| Beach Utility Shed | 0x03 | 0x23 |
| Nublar Utility Shed | 0x04 | 0x24 |
| Ship | 0x05 | 0x25 |
| **Filler** | | |
| First Aid Kit | 0x00 | 0x30 |
| Primary Weapon Ammo | 0x01 | 0x31 |
| Secondary Weapon Ammo | 0x02 | 0x32 |
| **Traps** | | |
| Dilophosaur Spit Trap | 0x00 | 0x40 |
| Shock Trap | 0x01 | 0x41 |

## Flag Split

In vanilla *Jurassic Park*, each ID card and battery uses a single flag value in WRAM (`0x0000` / `0x00` for uncollected, `0xFFFF` / `0xFF` for collected) to serve a double purpose: determining whether the item has been picked up from its map location, and whether the player currently holds the item in their inventory.

To prevent collecting a randomized check from falsely granting the player the vanilla item at that spot (or hiding a check when the player receives its vanilla item early), JPRando splits each flag into two independent halves:

| Flag Type | Size | Location Checked Mask | Item Owned Mask |
| :--- | :---: | :---: | :---: |
| **Batteries** (`$1DE4` base) | 8-bit | `0x0F` | `0xF0` |
| **ID Cards** (`$0253` base) | 16-bit | `0x00FF` | `0xFF00` |

## Outdoor Item Handling
Outdoor pickups are stored as world entities across 27 parallel WRAM arrays populated at game start from the ROM placement and template tables (see [World Entity Tables (Outdoors)](./entitytables.md) for full array layouts).

* **Template Table Relocation & Expansion:** Because vanilla does not spawn batteries (or ID cards other than John Hammond's) on the overworld, JPRando relocates the 101-entry ROM Item Template Table (`$81B5B3`) to free space, updates the long-indexed `LDA` pointers in the init routine (`$81B451`–`$81B478`), and appends 16 new 12-byte template entries (`101`–`114`) for all ID cards and batteries.
* **Repurposed WRAM Offset Field:** In vanilla, template offset `+4` (copied to `0x7E43CA`) holds a direct WRAM offset used to set collection flags. JPRando repurposes this field to store the item's **encoded item ID**.
* **Pickup Hooks:**
  * **ID Cards & Batteries (`$80C302`):** Hooks the `0x0010` entity behavior handler to catch subtypes `0x002B` (ID cards) and `0x002D` (batteries), reads the encoded item ID from `0x7E43CA,X`, writes it to the local item delivery mailbox, and plays the pickup chime (`$00A8`).
  * **Raptor Eggs (`$80CE52`):** Hooks the egg pickup handler to despawn the entity (`$7E3038,X = 0`), bypass the vanilla egg counter/textbox logic (which is deferred to the delivery pipeline), write the encoded egg ID to the local item delivery mailbox, and play the egg chime (`$008F`).

## Indoor Item Handling

While the outdoor map uses parallel WRAM arrays to track entities, indoor maps rely directly on the main ID card and battery flags to determine whether an item renders and can be picked up. JPRando allocates two custom lookup tables in ROM (`Battery Pickup Table - Indoor` and `ID Card Pickup Table - Indoor`) that store the encoded item ID placed at each indoor check.

### Batteries

When picking up a battery off of the floor in an indoor section, the game looks up the battery index from a separate table in ROM at CPU address 0xA1A670 (ROM address 0x10A670).  This table is indexed by the current map ID and holds the offset into the battery table for this battery.

```asm
; Snippet from the vanilla battery pickup routine
A1A652  AE B5 16       LDX $16B5      ; Load current map ID
A1A655  BF 70 A6 A1    LDA $A1A670,X  ; Get battery index from the table (indexed by map ID)
A1A659  29 FF 00       AND #$00FF
A1A65C  AA             TAX
A1A65D  E2 20          SEP #$20       ; 8 bit accum mode (battery flags are only 1 byte)
A1A65F  A9 FF          LDA #$FF
A1A661  9D E4 1D       STA $1DE4,X    ; Set this battery as acquired
A1A664  C2 20          REP #$20
A1A666  A9 FF FF       LDA #$FFFF
A1A669  8D 69 02       STA $0269      ; Set the "current building's battery" flag
```

JPRando hooks `$A1A65F` to `ORA` the **Location Checked** bitmask into the battery's flag byte (`$1DE4,X`), read the encoded item ID from `Battery Pickup Table - Indoor` (indexed by `X`), and write it to the local item delivery mailbox (skipping the write if the value is `0x00` / `APItem`).

> [!NOTE]
> Since the item picked up may not actually be the battery for this building, the code to set the current building battery flag is removed.  This gets handled as part of the item delivery pipeline.

### ID Cards

When picking up an ID card indoors, the game loads the card's word offset from map data (`$AED8,Y`) into `X` and writes `0xFFFF` into the ID card flag table (`$800253,X`) before displaying the item text and playing the pickup chime:

```asm
A1A388  B9 D8 AE       LDA $AED8,Y    ; Grab card index from map data
A1A38B  AA             TAX
A1A38C  A9 FF FF       LDA #$FFFF     ; Hook here
A1A38F  9F 53 02 80    STA $800253,X  ; Write 0xFFFF to the collected card index
A1A393  BF B0 DF A4    LDA $A4DFB0,X  ; Load string index
A1A397  22 0D DF A4    JSL $A4DF0D    ; Display string
A1A39B  A9 A8 00       LDA #$00A8     ; Load card pickup sound effect
A1A39E  20 4D B5       JSR $B54D      ; Play sound effect
A1A3A1  6B             RTL
```

JPRando hooks `$A1A38C` to `ORA` the **Location Checked** mask into the ID card's 16-bit flag word (`ID_TABLE_BASE,X`), look up the encoded item ID from `ID Card Pickup Table - Indoor` (indexed by `X`, which is already word-aligned), and send it to the local item delivery mailbox before returning to let the vanilla string and sound effect routines run.
