# Entrance Randomization

This document describes the architecture, graph model, shuffling/validation logic, and ROM modifications used to randomize building entrances in JPRando.

## Overview

JPRando randomizes the **10 overworld building entrances** on Isla Nublar using a **coupled (reversible)** entrance model:

* Entering an overworld doorway leads to a shuffled interior entry map (`MapId`), and exiting that interior returns the player to the paired overworld entrance's coordinates.
* Multi-entrance buildings—such as the **Visitor Center** (Main Entrance + Roof Entrance) and the **Raptor Nest** (North + East Entrances)—retain their internal connections, allowing the overworld graph to route through buildings into otherwise gated overworld regions (such as `OW_VISITOR_CENTER_ROOF`, `OW_NORTHWEST_REGION` behind Gate 1, or `OW_RAPTOR_NEST_REGION` behind Gate 2).
* Interior elevators and internal doors (`ConnectorType.ELEVATOR` and `ConnectorType.STATIC`) remain static in the current implementation.

## Map Graph & Region Model (`jpmap.py`)

The world is modeled as a directed graph (`MapData`) starting at `JPRegion.OW_SOUTH_REGION` (Gate 3, which begins unlocked):

* **Nodes (`MapNode`):** Represent granular logical regions across the overworld and building interiors. Every `Location` (item check) and `Event` (story flag such as `REBOOT_PARK_SYSTEMS` or `SECURITY_LEVEL_1`) is attached directly to a `MapNode` and is unconditionally awarded upon entering that node. Overworld entry nodes also store their engine `MapId`.
* **Connectors (`Connector`):** Directed edges between `MapNode`s categorized by `ConnectorType`:
  * `BUILDING`: External doors bridging overworld regions and interior entry levels. These are the connectors shuffled by entrance randomization.
  * `ELEVATOR`: Floor-to-floor transitions inside buildings (currently static).
  * `STATIC`: Overworld gates, dark rooms, and keycard-locked doors (never shuffled).
* **Coupled Reversibility:** When `_connect_nodes()` initializes the graph, any `Connector` marked `reversible=True` automatically generates an inverse `Connector` on `to_node` and cross-links the pair via `linked_exit`. One-way transitions—such as doors requiring an ID card to enter from one side (`VISITOR_CENTER_ENTRY` → `STAFF_ELEVATOR`, `RAPTOR_PEN_B2` → `RAPTOR_ENTRY`) or the one-way elevator requirement from `VISITOR_CENTER_B1` to `RAPTOR_PEN_B2_RAPTOR_ENTRY`—are modeled as explicit `reversible=False` edges.
* **Access Rules (`Rules`):** Represented in Disjunctive Normal Form (`list[list[Reward]]`), where an outer list represents **OR** branches and an inner list represents **AND** requirements (e.g., `[[Battery.SHIP, Event.DESTROY_RAPTOR_NEST]]`). `None` or an empty list indicates unrestricted access.

## Shuffling & Reachability Validation (`jpmap.py`)

Entrance randomization and item placement validation rely on a breadth-first graph traversal (`sweep_map`) that tracks collected `Reward`s (items and events) in a `Counter`:

1. **Entrance Shuffle (`shuffle_map`):**
   * Collects all `ConnectorType.BUILDING` exits from the five overworld regions, detaches their `linked_exit` return connectors, shuffles the target interior `MapNode` list, and rebuilds the coupled reverse edges.
   * Runs `sweep_map()` assuming **full inventory** (all batteries, ID cards, and eggs) to verify that the shuffled topology has zero unreachable nodes (`len(unreachable_nodes) == 0`), retrying up to `max_attempts` (default `100`) if a softlocked layout is generated (for example, isolating the Visitor Center Roof without a path out).
2. **Full-Seed Validation (`validate_map`):**
   * After items are placed into `treasure_map`, runs `sweep_map()` starting from an **empty inventory** (`[]`).
   * Because every `Location` and `Event` is granted unconditionally upon reaching its parent `MapNode`, verifying that `unreachable_nodes` is empty guarantees **100% region traversal and 100% item collection**.

## Entrance Definitions & Coordinate Data (`entrancetypes.py`)

`entrancetypes.py` defines the enums and ROM lookup metadata bridging logical graph nodes to SNES engine IDs and coordinates:

* **`OWEntrance`:** Enumerates the 10 overworld building entrances eligible for shuffling.
* **`MapId`:** Maps all 24 engine maps (`0x00` Overworld through `0x17` Ship Sublevel 4).
* **`ENTRANCE_DATA` & `COORD_IDX_TABLE`:** Pairs each `OWEntrance` with its vanilla `MapId`, ROM `building_table_idx`, and overworld `ExitCoords` (`X`, `Y`, and elevation `Z`, where `0x0800` is ground level and `0x4000` is elevated terrain).

| Overworld Entrance (`OWEntrance`) | Vanilla Interior (`MapId`) | Table Index | Exit Coords `(X, Y, Z)` |
| :--- | :--- | :---: | :---: |
| **North Utility Shed Entrance** | `NORTH_UTILITY_SHED_ENTRY_LEVEL` (`0x01`) | `0` | `(0x0520, 0x01F0, 0x0800)` |
| **Raptor Pen Entrance** | `RAPTOR_PEN_ENTRY_LEVEL` (`0x02`) | `1` | `(0x0A70, 0x02C0, 0x4000)` |
| **Visitor Center Roof Entrance** | `VISITOR_CENTER_ROOF_LEVEL` (`0x03`) | `2` | `(0x0670, 0x0530, 0x4000)` |
| **Visitor Center Entrance** | `VISITOR_CENTER_ENTRY_LEVEL` (`0x04`) | `3` | `(0x0670, 0x05D0, 0x0800)` |
| **Beach Utility Shed Entrance** | `BEACH_UTILITY_SHED_ENTRY_LEVEL` (`0x05`) | `4` | `(0x0340, 0x0DF0, 0x0800)` |
| **Nublar Utility Shed Entrance** | `NUBLAR_UTILITY_SHED_ENTRY_LEVEL` (`0x06`) | `5` | `(0x0820, 0x0DF0, 0x0800)` |
| **Ship Entrance** | `SHIP_ENTRY_LEVEL` (`0x07`) | `6` | `(0x0ED0, 0x0B70, 0x0800)` |
| **Raptor Nest North Entrance** | `RAPTOR_NEST_NORTH_ENTRANCE` (`0x08`) | `7` | `(0x0BB0, 0x0070, 0x0800)` |
| **Raptor Nest East Entrance** | `RAPTOR_NEST_EAST_ENTRANCE` (`0x09`) | `9` | `(0x0F00, 0x05C0, 0x0800)` |
| **Secret Area Entrance** | `SECRET_LEVEL` (`0x0A`) | `11` | `(0x0B74, 0x0B00, 0x4000)` |

> [!NOTE]
> Indices `8` and `10` in the ROM's building and coordinate tables are unused duplicate Raptor Nest entries left in the vanilla ROM and are intentionally skipped by `COORD_IDX_TABLE` and `ENTRANCE_DATA`.

## ROM Patching (`entrancewriter.py`)

In vanilla *Jurassic Park*, transitions between the overworld and indoor buildings are driven by two ROM lookup tables:

| Table | ROM Address | Entry Size | Layout & Purpose |
| :--- | :---: | :---: | :--- |
| **Building Map ID Table** | `0x8907` | 4 bytes | Indexed by `building_table_idx`. The upper 2 bytes (`+2`, little-endian) store the destination indoor **Map ID** loaded when entering the building door. |
| **Overworld Exit Coordinate Table** | `0x8947` | 8 bytes | Indexed by `COORD_IDX_TABLE[map_id]`. Stores the overworld **X** (`+0`), **Y** (`+2`), and **Z / elevation** (`+4`) coordinates (each 16-bit little-endian) where the player spawns when exiting that indoor map. |

### Patching Flow

When `apply_entrance_rando()` runs, it collects all `ConnectorType.BUILDING` exits across the five overworld regions and updates both tables for each shuffled connection:

1. **Redirect Building Entry:** Looks up the overworld entrance's `building_table_idx` from `ENTRANCE_DATA` and overwrites bytes `+2..+3` of its entry in the **Building Map ID Table** (`0x8907`) with the target interior node's `map_id`.
2. **Pair Overworld Exit Coordinates:** Looks up `coord_idx` for that target `map_id` via `COORD_IDX_TABLE` and writes the overworld entrance's `(X, Y, Z)` coordinates into the **Overworld Exit Coordinate Table** (`0x8947`), ensuring that exiting the interior drops the player back outside the paired overworld door.

## Future Work

* **Elevator Shuffle:** Currently, interior elevators (`ConnectorType.ELEVATOR`) are modeled as static edges connecting two floors. Supporting multi-floor elevator randomization will require redefining elevators as dedicated hub `MapNode`s with multiple floor connectors, alongside a dual-stage shuffle routine that shuffles building entrances and interior elevator networks without introducing softlocks (such as locking `Event.CLEAR_SHIP` behind unreachable Ship sublevels).
* **Randomized Starting Location:** The graph model already tracks `MapData.start` dynamically rather than hardcoding `OW_SOUTH_REGION`. Implementing randomized starting spawns will require adding a lookup table of valid overworld spawn coordinates `(X, Y, Z)` and updating `MapData.start` during map generation before running reachability validation.
