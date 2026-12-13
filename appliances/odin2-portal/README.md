# Odin 2 Portal

An AYN Odin 2 Portal (16 GB RAM, 1 TB internal storage), the first Game Appliance. RomM alone delivers its games,
BIOS files and metadata, and holds its saves (ADR 0022). Argosy, RomM's Android launcher, is its home screen and
its only RomM client. The device belongs to one person and pairs to their RomM account. It stays on stock,
unrooted firmware.

What this folder declares:

| Path | Contents |
|---|---|
| `apps.yaml` | Every app, pinned by version and APK sha256. Renovate proposes the bumps. |
| `retroarch/` | The keys this repo sets in `retroarch.cfg`, and per-core overrides, core options and shader presets. |
| `device/` | Each standalone app's settings: Argosy's platform setup, and Dolphin's, Azahar's, PPSSPP's and ARMSX2's. |
| `apply` | Installs the apps and pushes the configuration over adb (`./apply` alone lists its commands). |

`apply` needs `adb` and [uv](https://docs.astral.sh/uv/). Nothing here checks for drift: a Game Appliance is not a
Host. Change a setting by PR, then run `./apply push`. A setting changed only on the device is lost at the next
push, or kept only until the next rebuild.

## Paths

Everything is on internal storage. The microSD card isn't used. Each app has one root:

| App | Root | Holds | Pushed from |
|---|---|---|---|
| Argosy | `/sdcard/ROMs/<fs_slug>` | ROMs, a cache Argosy fills from RomM (Global ROM Path) | (set on the device) |
| Argosy | `/sdcard/argosy-settings.json` | Its settings export, imported from About | `device/argosy/` |
| RetroArch | `/sdcard/RetroArch` | `saves/<core>`, `states/<core>`, `system` (BIOS), `config/<core>` and `config/remaps`, `shaders`, `playlists`, `downloads`, `temp`, `logs`, `screenshots`, `thumbnails`, `cheats` | `retroarch/` (except `retroarch.cfg`) |
| RetroArch | `Android/data/com.retroarch.aarch64/files/retroarch.cfg` | Its configuration. Argosy always launches RetroArch with this file. | `retroarch/retroarch.cfg` |
| Dolphin | `Android/data/org.dolphinemu.dolphinemu/files` | `GC/<region>/Card A` and `Wii/title` (saves), `StateSaves`, `Config` | `device/dolphin/` |
| ARMSX2 | `Android/data/com.armsx2/files` | `memcards` (saves), `sstates`, `bios`, `armsx2-settings.json` | `device/armsx2/` |
| Azahar | `/sdcard/Azahar` | `sdmc` (saves), `nand`, `states`, `config`, `gpu_drivers` | `device/azahar/` |
| PPSSPP | `/sdcard/PSP` (the memory stick) | `SAVEDATA`, `PPSSPP_STATE`, `SYSTEM` | `device/ppsspp/` |

These are each emulator's own defaults, which is where Argosy looks for saves and states. RetroArch keeps what it
installs itself (cores, core info, assets, its own overlays and controller profiles) in its app storage,
`/data/user/0/com.retroarch.aarch64`. Argosy reads `savefile_directory`, `savestate_directory` and
`system_directory` from `retroarch.cfg` to sync saves and states and to place BIOS files.

RetroArch ignores a folder setting whose folder doesn't exist and falls back to its default without saying so.
So `apply push` creates every folder `retroarch.cfg` declares. It also makes every file it writes group-writable,
so the app that owns the folder, and Argosy, can change it.

## Emulators

Every emulator's saves sync through Argosy. States sync wherever Argosy supports them. Where it doesn't, they
stay on the device and aren't protected. `device/argosy/argosy-settings.json` pins each platform's emulator and
core by RomM's slug, so an import sets them all.

| Platform (RomM slug) | Emulator | Argosy core | States |
|---|---|---|---|
| NES (`nes`), Famicom Disk System (`fds`) | RetroArch: Mesen | `mesen` | synced |
| SNES (`snes`) | RetroArch: bsnes (Snes9x for any game too slow) | `bsnes` (`snes9x`) | synced |
| Game Boy / Color (`gb`, `gbc`) | RetroArch: Gambatte | `gambatte` | synced |
| Game Boy Advance (`gba`) | RetroArch: mGBA | `mgba` | synced |
| Mega Drive, Master System, Game Gear, Sega CD (`genesis`, `sms`, `gamegear`, `segacd`) | RetroArch: Genesis Plus GX | `genesis_plus_gx` | synced |
| 32X (`sega32`) | RetroArch: PicoDrive | `picodrive` | synced |
| TurboGrafx-16, PC Engine CD (`tg16`, `turbografx-cd`) | RetroArch: Beetle PCE Fast | `mednafen_pce_fast` | synced |
| FinalBurn Neo (`fbneo`) | RetroArch: FBNeo | `fbneo` | synced |
| N64 (`n64`) | RetroArch: Mupen64Plus-Next, GLideN64 | `mupen64plus_next_gles3` | synced |
| PS1 (`psx`) | RetroArch: Beetle PSX HW (SwanStation for any game too slow) | `mednafen_psx_hw` | synced |
| Saturn (`saturn`) | RetroArch: Beetle Saturn (Yabasanshiro for any game too slow) | `mednafen_saturn` | synced |
| Dreamcast (`dc`) | RetroArch: Flycast | `flycast` | synced |
| DS (`nds`) | RetroArch: melonDS DS | `melondsds` | synced |
| PSP (`psp`) | PPSSPP | (standalone) | synced |
| GameCube, Wii (`ngc`, `wii`) | Dolphin | (standalone) | **device only** |
| PS2 (`ps2`) | ARMSX2 | (standalone) | **device only** |
| 3DS (`3ds`) | Azahar | (standalone) | **device only** |

Out of scope on this device: the rest of RomM's platforms. That's arcade (MAME), SuperGrafx, 3DO, Atari 2600,
7800, Lynx and Jaguar, Jaguar CD, CD-i, ColecoVision, Intellivision, Neo Geo CD, Neo Geo Pocket and Color,
WonderSwan and Color, and C64. Their sync is off in Argosy. Intellivision and Jaguar CD also have no core Argosy
can launch. Switch is served by Ownfoil, not RomM. Wii U, PS3 and Vita are out until their Android emulators stop
calling themselves experimental.

### RetroArch

As `retroarch/` declares it:
- **Video:** Vulkan.
- **Audio:** OpenSL at 64 ms. RetroArch has no AAudio driver on Android.
- **Latency:** run-ahead (1 frame, second instance) on the 8/16-bit and FBNeo cores. Preemptive Frames on bsnes.
- **Shaders:** crt-easymode on home consoles, lcd-grid-v2 on handhelds (Game Gear by its folder, `gamegear`, in
  Genesis Plus GX). PS1 and N64 render at native resolution, because the CRT shader expects native lines.
- **Menu:** the Back button. No on-screen overlay.
- **Saves and states:** SRAM written every 10 s, and the auto state saved on exit and loaded on start, in
  per-core folders.
- **RetroAchievements:** softcore. Hardcore would turn off states. Argosy writes the login (see Set up).
- **Sync:** Cloud Sync off.

### Standalone emulators

As `device/` declares them:
- **Dolphin:** Vulkan, 3× resolution, asynchronous shaders (skip drawing), shaders compiled before a game starts,
  VSync off, no touch overlay. A full GameCube pad map, and a Wii Remote with Nunchuk (right stick aims, R2 is B,
  R1 shakes). Back opens the menu; hold it to stop.
- **Azahar:** Vulkan, 4× resolution, asynchronous shaders, VSync off, large-screen layout. Its pad map is the
  auto-map for an Xbox-style pad. Back opens the menu.
- **PPSSPP:** Vulkan, 4× resolution, low-latency present with no frame buffering, AAudio, no touch controls. Its
  default pad map fits. L2 opens the menu, R2 fast-forwards.
- **ARMSX2:** Vulkan, 3× resolution, VSync off, AAudio. It reads `armsx2-settings.json` **only on its first run**
  and keeps its settings in private storage after that, rewriting `PCSX2-Android.ini` on every launch. So change
  its settings here, then clear its data and push again (`adb shell pm clear com.armsx2`, then `./apply push`).

Every emulator unpacks a custom GPU driver into its private storage, which adb can't reach. So drivers are
installed by hand, once per emulator (Set up, step 6).

## Set up, or rebuild

On a new device, or after a factory reset:

1. **AYN settings**, from the pull-down panel. adb can't set them:
   - Display at **60 Hz**.
   - **Performance** mode and **Smart** fan. Switch to High Performance by hand for a heavy PS2, GC/Wii or 3DS
     game.
   - Controller style **Xbox**. Every pad map here assumes it: the bottom face button is A.
   - Turn on USB debugging (Settings → About → tap the build number, then Developer options).
2. **Install:** `./apply install`. Then, in Play Store, turn off auto-update for any of these apps that Play also
   lists.
3. **First launch of each app**, then quit it:
   - RetroArch. Online Updater: **Update Core Info Files**. Download every core in the table from Core Downloader.
   - Dolphin.
   - Azahar: choose `/sdcard/Azahar` as its user folder.
   - PPSSPP: choose internal storage as the memory stick, in a folder named `PSP`, which makes `/sdcard/PSP`.
   - Leave ARMSX2 closed: it has to read its settings on its first run, which is after the push.
4. **Push:** `./apply push`.
5. **RetroArch again:** Online Updater → **Update Slang Shaders**. They download into `/sdcard/RetroArch/shaders`.
6. **Standalone emulators**, by hand:
   - **ARMSX2:** download the PS2 firmware in Argosy first (step 7), then open ARMSX2. In its first-run setup:
     - App data: **Internal** (app-private storage, `Android/data/com.armsx2/files`).
     - BIOS: ARMSX2 always reads BIOS files from `Android/data/com.armsx2/files/bios`, whatever data folder is
       chosen, and Argosy puts them there. But its setup only imports from a folder you pick, which copies each
       BIOS into that folder, and Android's picker can't open `Android/data`. So stage one first:
       `adb shell 'mkdir -p /sdcard/Download/PS2-BIOS && cp /sdcard/Android/data/com.armsx2/files/bios/ps2-0230a-20080220.bin /sdcard/Download/PS2-BIOS/'`.
       Pick `Download/PS2-BIOS`, which gives v2.30 USA, then delete it:
       `adb shell rm -r /sdcard/Download/PS2-BIOS`.
     - Accept its own Turnip driver.

     Then Settings → Hotkeys: bind **Menu** to Back. Turn off the on-screen controls. Check Graphics → internal
     resolution: setup leaves it at Native although it adopts the rest of `armsx2-settings.json`, so set **3×**.
   - **Dolphin** and **Azahar:** install a Turnip driver from each one's GPU driver menu. The one in use is
     StevenMXZ's Turnip v27.0.0-R3 (`Turnip_v27.0.0-R3.zip` from release `v40` of `StevenMXZ/freedreno_turnip-CI`,
     sha256 `3a3da776b614550fe8822363bfe7bacca8bc22a5e743d221c196333a54a07add`).
     - Azahar lists any driver zip copied into `/sdcard/Azahar/gpu_drivers`: choose it in GPU Driver Manager.
       Azahar keeps the choice in private storage.
     - Dolphin installs from a file you pick, e.g. a copy in `/sdcard/Download`. It records the choice as
       `GFX.ini` `DriverLibName` (`libvulkan_freedreno.so`), which `pull` captures. Don't declare it before the
       driver is installed. If a newly picked driver doesn't show there, choose Default, then the driver again.
     - In Azahar, turn off the touch overlay from the in-game menu.
   - **PPSSPP:** keep the stock driver. PPSSPP's docs say a custom one gains little.
7. **Argosy:**
   - **Home app:** make it the default home app.
   - **Pairing:** pair with `https://rmm.<domain>` by code, signing in as the device's owner, and approve the
     code under RomM → Profile → Devices.
   - **Settings:**
     - Settings → Storage → Global ROM Path: `ROMs` on **internal storage**.
     - Allow Remote Installs: on.
     - About → Show update prompt: off.
   - **Restore:** About → Import `argosy-settings.json`, which `push` put on the device. It sets each
     platform's emulator and core.
   - **Sync:** turn sync on for the platforms in the table and off for the rest.
   - **RetroAchievements:** sign in, then choose **Push to RetroArch**. Signing in alone doesn't write
     RetroArch's login.
   - **BIOS:** download each platform's firmware from Argosy's firmware screen. It places RetroArch's in
     `/sdcard/RetroArch/system`, and the standalone emulators' where each looks.
8. **Capture**, after changing a setting on the device:
   - Argosy → About → Export.
   - `./apply pull`. It copies Argosy's export and the standalone emulators' settings into `device/`, and leaves
     out any key that looks like a credential or identifies the device.
   - Review the diff and open a PR.

## Check it

Before calling the configuration done, and after any change to the emulators, check one game per platform:
- It launches from Argosy and runs at full speed.
- The controls work. In Dolphin, check the GameCube map and a Wii game with the Nunchuk. Fix any mapping in
  Dolphin's own screen, then capture it.
- The emulator's menu opens from the controller.
- A save made in it appears in RomM.
- After deleting the game's local save, the save comes back from RomM.

Also try ParaLLEl-RDP with Turnip on N64. RetroArch's own tests found it broken on the stock driver. If it renders
correctly and runs at full speed, make it the default in `Mupen64Plus-Next.opt`.

Rebuild once: factory reset, then the set-up steps above. Every synced save must come back. That's what makes
losing the device cost nothing that had synced.

## If the device is lost

Delete it under RomM → Profile → Devices. That revokes Argosy's token. The device holds no other RomM
credential. Its RetroAchievements login is revoked from that account.
