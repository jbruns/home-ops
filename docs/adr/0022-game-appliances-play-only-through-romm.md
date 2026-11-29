# Game Appliances get games and keep saves only through RomM; every emulator's saves must sync

A Game Appliance (the first is an Android handheld) needs games, BIOS files, metadata and somewhere authoritative for its saves. The `games` SMB share already lets appliances read the Games Library as `gaming`. We decided that **a Game Appliance that can use RomM gets everything only through RomM, and RomM's copy of its saves is the authoritative one**:

- **One path in.** Games, BIOS files, metadata and artwork reach the appliance only through a RomM client (on Android, Argosy, RomM's own launcher, which is also the home screen). The appliance holds no `gaming` credential and does no scraping of its own. The `games` share stays for appliances that cannot use RomM.
- **Saves must sync; states may not.** An emulator is allowed only if the RomM client syncs its saves, so losing the appliance loses nothing that has synced and it needs no Device Backup. Save states are synced where the client supports it. Where it does not, the configuration marks them as device-only, so nobody relies on them. That is why ARMSX2 is used rather than NetherSX2, and RetroArch cores are used rather than standalone emulators with no sync.
- **One sync path, one credential.** The RomM client is the only thing that syncs. RetroArch's own Cloud Sync to RomM stays off: it would write the same save slot, sync RetroArch's configuration over the declared one, and need a RomM password the IdP does not control. The client pairs with a device token that stays on the appliance and can be revoked in RomM, so the declared configuration holds no secrets.
- **Declared here, applied by the Operator.** A Game Appliance is not a Host. The repo declares its apps (pinned APKs, tracked by Renovate), its emulator configuration and the client's exported settings. The Operator applies them over `adb` and follows a checklist for what `adb` cannot reach. Nothing checks for drift.
- **One owner each.** RomM keeps saves per user, so each Game Appliance pairs to one person's RomM account.

## Considered Options

- **Read the Library over SMB, as the share's design allowed**: rejected; saves would have no authority, and metadata would be scraped twice.
- **Allow emulators whose saves don't sync, with a warning**: rejected; "nothing lost that has synced" would quietly stop being true.
- **Require state sync too**: rejected; it would push GameCube/Wii, PS2 and 3DS onto slower built-in cores.
- **Switch through Ownfoil**: rejected for now; it is a second delivery path. Switch stays off Game Appliances until RomM serves it.
