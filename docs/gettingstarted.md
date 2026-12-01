# JPRando

JPRando is a randomizer for the SNES version of Jurassic Park.

## What gets randomized

The following items are randomized:
 - 9 ID Cards
 - 6 Night Vision Batteries
 - 18 Raptor Eggs

 Optionally, overworld entrances can also be randomized.

 When playing in multiworld, story events can also trigger rewards.  Extra filler/trap items have been created to account for these extra check locations:
 - First Aid Kit (full heal)
 - Primary Weapon Ammo (+10 ammo to primary weapon)
 - Secondary Weapon Ammo (+10 ammo to secondary weapon)
 - Dilophosaur Spit Trap (causes the player to wander briefly as though hit by dilophosaur spit)
 - Shock Trap (Damages the player and causes the shock animation like touching an electric fence)

## What else has changed

There are a number of optional quality-of-life patches available. See the application help for more information about these patches.

## How to play

JPRando offers two ways to play. Standalone and Multiworld through Archipelago.

### Standalone

Download this repository from github.

Install it as a python package: `pip install jprando/`

Copy and modify the docs/settings.toml file with your preferred options.

Run the randomizer `python -m jprando --input-file <vanilla/rom/path> --output-file <output/file/path> --settings-file settings.toml`

The output ROM file will be generated at the given path.

For additional option info, run `python -m jprando --help`

### Multiworld (Archipelago)

See published jprando apworld file and instructions.
