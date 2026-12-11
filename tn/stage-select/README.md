# Stage Select

Stage Select audits Source Sets against their DATs, repairs them, and builds Selections into Library Folders (an Owned
Application, ADR 0018). It mounts the whole Games dataset read-write at `/data/games`, as one bind (ADR 0009), so a
move between a Source Set, a Library Folder, the Ingest Folder and the Additions Root is a rename. It writes only where
its registered Roots allow: Library Folders in the Root `play`, the Source Sets listed in the Root `sources`'s writable
paths, the Ingest Folder and the Additions Root. It keeps its SQLite store and DAT files in the volume
`stage-select_store`. It has no configuration file: auth comes from the environment in `compose.yaml`, and the Roots
are registered in the store. Its own README, at the pinned version, documents the commands, API and settings.

## Roots

A new store has no Roots; the workbench's setup page (or Settings → Roots) registers them. Register these:

| Root | Path | Kind | Writable |
|---|---|---|---|
| `sources` | `/data/games/sources` | general | no; writable paths: the Source Sets repairs may change (below) |
| `play` | `/data/games/library` | general | yes |
| `ingest` | `/data/games/ingest` | ingest | yes |
| `additions` | `/data/games/additions` | additions | yes |

Never register `/data/games` itself, or `switch/`: the mount reaches them, but no Root should.

## Permissions

Stage Select runs as `stage-select` (uid 4015, group `media`), with group `gaming` added. Group `gaming` owns the Games
tree, and `host/truenas/storage.yaml` declares its modes: setgid folders, `2770`, with a default ACL that keeps it
group-writable (ADR 0009). New files then take group `gaming`, so RomM, and Game Appliances that cannot use RomM, can read them.

The exception is each `.stage-select` folder, inside a Source Set or a Library Folder, and every folder under it (e.g.
`retained/`). Stage Select uses one only if its own uid owns it and its permission bits are exactly `700`; the setgid
bit a folder inherits here (`2700`) doesn't matter. Otherwise it refuses the plan with "is not Stage Select's own
private folder" or "is no longer private to this service", and writes nothing.
The drift check doesn't read these folders. A recursive change to the tree's permissions must skip them, or be
followed, as root on the Host, by:

```sh
find /mnt/andromeda/games \( -path '*/.stage-select' -o -path '*/.stage-select/*' \) -exec chown 4015:gaming {} +
find /mnt/andromeda/games -type d \( -path '*/.stage-select' -o -path '*/.stage-select/*' \) -exec chmod 700 {} +
```

This prints nothing once they're right:

```sh
find /mnt/andromeda/games \( -path '*/.stage-select' -o -path '*/.stage-select/*' \) \
  \( ! -user 4015 -o -type d \( ! -perm -0700 -o -perm /077 \) \) -print
```

## The workbench

Open `https://stageselect.<domain>/` and sign in through the IdP. The workbench needs no other credential.

- **Upload a DAT:** DATs → upload, then choose the provider (e.g. `No-Intro`).
- **Register a Source Set:** in the Root `sources`, the folder's path inside it (e.g. `No-Intro/Atari - Atari 2600`)
  and its DAT.
- **Audit:** open the Source Set and start an Audit. Jobs shows its progress live.
- **Build:** make a Library Folder directly in the Root `play`, named after RomM's platform (e.g. `nes`) bound to the system, Source Set and
  Selection Profile, then plan a build, review the plan and approve it.

## Library Folders

Library Folders live directly in the Root `play`, `games/library`, one per platform and named after RomM's platform
(today `nes`), because RomM reads `games/library` as its `roms/` folder (`tn/romm`). Registering one needs a folder that
is empty or missing; Stage Select creates it. A folder an earlier release built keeps its files and its `.title-select/`
folder, and Stage Select won't adopt it: move it aside, register the folder again and build it, then delete the old
folder once you've kept what you want from it. Nothing else belongs in `games/library`: RomM reads every folder there
that doesn't start with a dot as a platform.

## RomM

Stage Select asks RomM to scan a platform after each Build, keeps RomM's public "Additions" collection, and compares
what RomM matched with what each Build made (the folder's RomM tab). It never writes names or metadata into RomM. Set it
up once RomM runs (`tn/romm/README.md` makes its user and token): Settings → Operations → RomM, with

- address `https://rmm.<domain>`;
- the token of RomM's `stage-select` user;
- root `play`, the Root whose folders RomM reads as platforms.

Then use Test connection. The token is kept in the store, so the store's Backup holds it; changing the address needs the
token again.

## Repairs, ingest and additions

A Source Set that repairs may change is listed in the Root `sources`'s writable paths (Settings → Roots); every other
Source Set stays read-only to Stage Select, though the mount could reach it. The first repair writes a
`.stage-select/marker` into the Source Set.

Drop files into `games/ingest` and scan the Ingest Folder from the workbench. Stage Select moves what it can place into
a Source Set or an additions set through a plan you approve, and keeps the rest aside. Additions sets live in
`games/additions`, one folder per system.

## Headless Audit

On the Host, this runs an Audit over the Client Path with the running container's Operator token, so the token never
leaves the Host in plain text:

```sh
sudo docker run --rm --label startup-order=skip --read-only --user 4015:1002 \
  --volumes-from stage-select:ro \
  -e STAGE_SELECT_OPERATOR_TOKEN_FILE=/run/secrets/stage_select_operator_token \
  "$(sudo docker inspect -f '{{.Config.Image}}' stage-select)" \
  audit --server https://stageselect.<domain> --set "Atari - Atari 2600"
```

`--set` takes the Source Set's name, not its path. The image is the one the running container uses. Progress and a
summary go to stderr; the JSON report goes to stdout, so add `> report.json` to keep it. It exits non-zero if the token
is refused, the Service can't be reached, or the Job fails.

## Monitoring

Besides its Probes and ContainerDown, Prometheus scrapes the Service's `/metrics` on the `metrics` network (job
`stage-select` in `tn/monitoring/prometheus/prometheus.yml`). The endpoint needs no sign-in there; from outside, it
is behind the IdP with the rest of the workbench. Four alerts read it, all at the Warning Tier, so they reach the
Digest:

| Alert | Fires when |
|---|---|
| `StageSelectJobFailed` | a Job failed in the last hour (an interrupted Job doesn't count) |
| `StageSelectSourceSetStale` | a Source Set has been stale for a day |
| `StageSelectLibraryFolderDrift` | the latest check of a Library Folder found entries Stage Select did not build |
| `StageSelectFetchFailed` | the latest fetch from a provider failed |

## Parking and resuming

The Service runs (`tier: warning`). To park it between milestones, set `deploy.replicas: 0` on `stage-select` and
`tier: info`, so ContainerDown doesn't fire for a declared Service with no container. Set `tier: info` on its scrape
target in `prometheus.yml` too, so TargetDown doesn't reach the Digest. The Probe labels, routers, volume
and secret stay; Probe targets come from running containers, so a parked Service has none, and Backups skip the store
while parked. Run `homelab-declared-containers` and open a PR; doco-cd Deploys either change.

The memory limit is twice the largest peak measured (`compose.yaml` notes it). The selection engine's memory grows
with the DAT, so measure again before adding a system with a much larger DAT, and raise the limit if it needs it.
