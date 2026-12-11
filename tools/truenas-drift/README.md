# truenas-drift

Reports every difference between the Host Configuration record ([`host/truenas/`](../../host/truenas/README.md))
and the Host (ADR 0015). Repo Tooling: the agent runs it after applying a record change, and it changes nothing.

It reads the record, decrypts `identifiers.sops.yaml` to turn roles into values, and reads the Host with
`hops truenas call --json`. Every listed setting is compared; unlisted settings are not compared with TrueNAS's
defaults. Lists are complete: an item on the Host that the record doesn't list is drift, except TrueNAS's
built-in users and groups and the media identities in `host/identities.tsv`.

## Run

```sh
uv run tools/truenas-drift/truenas_drift.py
uv run tools/truenas-drift/truenas_drift.py --unchecked
```

It prints nothing and exits 0 when the record and the Host match. Otherwise it prints one line per difference
and exits 1, or exits 2 when it can't read the record or the Host. Addresses, names and logins are printed
by role, never as values.

`--unchecked` also lists settings it could not compare. Today that is nothing: with hops 2.1.0 or later it reads
SMB share ACLs, the boot pool and the SSH password login groups, and compares commands by the fingerprint hops
prints in their place. An init/shutdown script or cron job declares its `command`, or `command_sha256` (the 12
hex digits of that fingerprint) where the text is not recorded; sudo commands are compared the same way. TrueNAS
masks the UI's chosen certificate, so it is compared only while the Host offers a single certificate.

It reads the Host with one `hops truenas batch`: one connection and one login for every call, so TrueNAS's login
rate limit doesn't slow a run.

Needs `uv`, `sops` with the Operator Key, and `hops` configured for the Host.

## Test

```sh
python3 -m pip install -r tools/requirements-test.txt
python3 -m pytest tools/truenas-drift
```

The tests use a synthetic record and Host; they need no hops, SOPS or Host.
