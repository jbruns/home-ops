# Odin 2 Portal

An AYN Odin 2 Portal (16 GB RAM, 512 GB internal, 2 TB microSD), the first Game Appliance. RomM alone delivers its
games, BIOS files and metadata, and holds its saves (ADR 0022). Argosy, RomM's Android launcher, is its home screen
and its only RomM client. The device belongs to one person and pairs to their RomM account. It stays on stock,
unrooted firmware.

What this folder declares:

| Path | Contents |
|---|---|
| `apps.yaml` | Every app, pinned by version and APK sha256. Renovate proposes the bumps. |
| `retroarch/` | The keys this repo sets in `retroarch.cfg`, per-core overrides, core options and shader presets. |
| `device/` | Settings made on the device (Argosy's export, the standalone emulators' `.ini` files), once pulled. |
| `apply` | Installs the apps and pushes the configuration over adb (`./apply` alone lists its commands). |

`apply` needs `adb` and [uv](https://docs.astral.sh/uv/). Nothing here checks for drift: a Game Appliance is not a
Host. Change a setting by PR, then run `./apply push`. A setting changed only on the device is lost at the next
push, or kept only until the next rebuild.

## Emulators

Every emulator's saves sync through Argosy. States sync wherever Argosy supports them. Where it doesn't, they
stay on the device and aren't protected.

| Platform | Emulator | Argosy core | States |
|---|---|---|---|
| NES | RetroArch: Mesen | `mesen` | synced |
| SNES | RetroArch: bsnes (Snes9x for any game too slow) | `bsnes` (`snes9x`) | synced |
| Game Boy / Color | RetroArch: Gambatte | `gambatte` | synced |
| Game Boy Advance | RetroArch: mGBA | `mgba` | synced |
| Mega Drive, Master System, Game Gear, Sega CD | RetroArch: Genesis Plus GX | `genesis_plus_gx` | synced |
| 32X | RetroArch: PicoDrive | `picodrive` | synced |
| PC Engine | RetroArch: Beetle PCE Fast | `mednafen_pce_fast` | synced |
| Arcade | RetroArch: FBNeo, MAME for what FBNeo can't run | `fbneo`, `mame` | synced |
| N64 | RetroArch: Mupen64Plus-Next, GLideN64 | `mupen64plus_next_gles3` | synced |
| PS1 | RetroArch: Beetle PSX HW (SwanStation for any game too slow) | `mednafen_psx_hw` | synced |
| Saturn | RetroArch: Beetle Saturn (Yabasanshiro for any game too slow) | `mednafen_saturn` | synced |
| Dreamcast | RetroArch: Flycast | `flycast` | synced |
| DS | RetroArch: melonDS DS | `melondsds` | synced |
| PSP | PPSSPP | (standalone) | synced |
| GameCube, Wii | Dolphin | (standalone) | **device only** |
| PS2 | ARMSX2 | (standalone) | **device only** |
| 3DS | Azahar | (standalone) | **device only** |

Out of scope: Switch (Ownfoil serves it, not RomM), and Wii U, PS3 and Vita, until their Android emulators stop
calling themselves experimental.

RetroArch, as `retroarch/` declares it:
- **Video:** Vulkan.
- **Latency:** run-ahead (1 frame, second instance) on the 8/16-bit and FBNeo cores. Preemptive Frames on bsnes.
- **Shaders:** crt-easymode on home consoles, lcd-grid-v2 on handhelds (Game Gear by its folder, `gamegear`, in
  Genesis Plus GX). PS1 and N64 render at native resolution, because the CRT shader expects native lines.
- **Saves and states:** SRAM written every 10 s, and the auto state saved on exit and loaded on start.
- **Folders:** save and state folders sorted per core.
- **RetroAchievements:** softcore. Hardcore would turn off states.
- **Sync:** Cloud Sync off.

## Set up, or rebuild

On a new device, or after a factory reset:

1. **AYN settings**, from the pull-down panel. They're global, and adb can't set them:
   - Display at **60 Hz**.
   - **Performance** mode and **Smart** fan. Switch to High Performance by hand for a heavy PS2, GC/Wii or 3DS
     game.
   - Turn on USB debugging (Settings → About → tap the build number, then Developer options).
2. **Install**: `./apply install`. Then, in Play Store, turn off auto-update for any of these apps that Play also
   lists.
3. **RetroArch:** open it once.
   - In Online Updater, run **Update Core Info Files**, **Update Slang Shaders** and **Update Overlays**.
   - Download every core in the table above from Core Downloader.
   - Quit RetroArch.
4. **Push**: `./apply push`.
5. **Argosy:**
   - **Home app:** make it the default home app.
   - **Pairing:** pair with `https://rmm.<domain>` by code, signing in as the device's owner, and approve the
     code under RomM → Profile → Devices.
   - **Settings:**
     - Settings → Storage → Global ROM Path: `ROMs` on the SD card.
     - Allow Remote Installs: on.
     - About → Show update prompt: off.
   - **Restore:** if `device/argosy/argosy-settings.json` exists, About → Import it. It holds the emulator and
     core per platform. Otherwise set each platform's emulator and core from the table.
   - **RetroAchievements:** sign in from Argosy, which writes RetroArch's credentials itself.
   - **BIOS:** download each platform's firmware. Argosy places it for the standalone emulators, but not for
     RetroArch: put RetroArch's into its `system` folder from Argosy's firmware screen.
6. **Standalone emulators**, if `device/` doesn't have their files yet:
   - Dolphin, ARMSX2 and Azahar: the Vulkan backend, and a current Mesa Turnip driver for Adreno 7xx, loaded from
     each one's GPU driver menu. Note the driver build you used in this README.
   - PPSSPP: Vulkan.
7. **Bezels:** choose a static overlay for each home-console core (Quick Menu → On-Screen Overlay), then add its
   `input_overlay` to that core's `.cfg` in `retroarch/config/` by PR.
8. **Capture:**
   - Argosy → About → Export.
   - `./apply pull`, which copies Argosy's export and the standalone emulators' `.ini` files into `device/`, and
     leaves out any key that looks like a credential.
   - Review the diff and open a PR.

## Check it

Before calling the configuration done, and after any change to the emulators, check one game per platform:
- It launches from Argosy and runs at full speed.
- A save made in it appears in RomM.
- After deleting the game's local save, the save comes back from RomM.

Also try ParaLLEl-RDP with Turnip on N64. RetroArch's own tests found it broken on the stock driver. If it renders
correctly and runs at full speed, make it the default in `Mupen64Plus-Next.opt`.

Rebuild once: factory reset, then the set-up steps above. Every synced save must come back. That's what makes
losing the device cost nothing that had synced.

## If the device is lost

Delete it under RomM → Profile → Devices. That revokes Argosy's token. The device holds no other RomM
credential. Its RetroAchievements login is revoked from that account.
