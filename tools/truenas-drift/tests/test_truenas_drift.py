"""Tests for truenas_drift.py. The Host is synthetic; they need no hops, sops or Host."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import truenas_drift as td  # noqa: E402

IDS = td.Identifiers({"addresses": {"host-v4": "192.0.2.10/24"}, "logins": {"operator": "alice"}, "names": {}})


def lines(r):
    return [IDS.redact(f"{f.where}: {f.message}") for f in r.drift]


def test_duplicate_key_is_an_error(tmp_path):
    f = tmp_path / "storage.yaml"
    f.write_text("datasets:\n  a/b: {}\n  a/b: {}\n")
    with pytest.raises(td.RecordError, match="duplicate key 'a/b' at line 3"):
        td.load_yaml(f)


def test_schedule_normalizes_names_numbers_and_omitted_fields():
    assert td.schedule({"minute": "00", "hour": "00", "dow": "7"}) == td.schedule({"minute": "0", "hour": "0", "dow": "sun"})
    assert td.schedule({"dow": "mon,tue"})["dow"] == "1,2"
    assert td.schedule({})["dom"] == "*"


def acl_entry(tag, perms, default=False, id=-1):
    return {"tag": tag, "id": id, "default": default,
            "perms": {"READ": "r" in perms, "WRITE": "w" in perms, "EXECUTE": "x" in perms}}


def posix_host(path, extra=()):
    base = [acl_entry("USER_OBJ", "rwx"), acl_entry("GROUP_OBJ", "rx"), acl_entry("OTHER", "")]
    return {"stat": {path: {"mode": 0o42750, "user": "alice", "group": "backups"}},
            "acl": {path: {"acltype": "POSIX1E", "acl": base + list(extra)}}}


def test_permissions_match_and_named_entries_are_drift():
    want = {"mode": "2750", "owner": "operator", "group": "backups"}
    r = td.Report()
    td.check_permissions("storage.yaml datasets.x", want, "/mnt/x", posix_host("/mnt/x"), IDS, r)
    assert r.drift == []

    host = posix_host("/mnt/x", [acl_entry("GROUP", "rx", id=1003), acl_entry("MASK", "rx")])
    td.check_permissions("storage.yaml datasets.x", want, "/mnt/x", host, IDS, r)
    assert lines(r) == ["storage.yaml datasets.x permissions acl: record [], Host [group:1003:r-x, mask::r-x]"]


def ident_host(users=(), groups=()):
    return {"user.query": [{"id": i, "builtin": False, **u} for i, u in enumerate(users, 100)],
            "group.query": [{"id": i, "builtin": False, "users": [], **g} for i, g in enumerate(groups, 200)],
            "api_key.query": []}


def test_unlisted_identities_are_drift_unless_in_identities_tsv():
    host = ident_host(users=[{"username": "plex", "uid": 4001}, {"username": "stray", "uid": 1099}],
                      groups=[{"group": "media", "gid": 1002}])
    r = td.Report()
    td.check_identities({}, host, IDS, r, ({"plex": 4001}, {"media": 1002, "gone": 1050}))
    assert lines(r) == ["identities.yaml users.stray: on the Host, not in the record",
                        "identities.tsv group gone: in the record, not on the Host"]


def smb_share(name, **kw):
    return {"name": name, "path": f"/mnt/{name}", "purpose": "DEFAULT_SHARE", "enabled": True, "browsable": True,
            "readonly": False, "options": {}, "audit": {"enable": False, "watch_list": []}, **kw}


def test_sharing_changed_extra_and_missing_shares_are_redacted():
    rec = {"smb": {"bindip": ["host-v4"]},
           "smb_shares": {"a": {"path": "/mnt/a", "readonly": True}, "b": {"path": "/mnt/b"}}}
    host = {"smb.config": {"bindip": ["192.0.2.99"]}, "nfs.config": {},
            "sharing.smb.query": [smb_share("a"), smb_share("c")], "sharing.nfs.query": []}
    r = td.Report()
    td.check_sharing(rec, host, IDS, r)
    out = lines(r)
    assert out == ["sharing.yaml smb bindip: record [<host-v4>], Host [192.0.2.99]",
                   "sharing.yaml smb_shares.a readonly: record true, Host false",
                   "sharing.yaml smb_shares.b: in the record, not on the Host",
                   "sharing.yaml smb_shares.c: on the Host, not in the record"]
    assert not any("192.0.2.10" in line or "alice" in line for line in out)


def test_main_exit_codes(monkeypatch, capsys):
    monkeypatch.setattr(td, "load_record", lambda: {})
    monkeypatch.setattr(td.Identifiers, "from_sops", classmethod(lambda cls: IDS))
    monkeypatch.setattr(td, "load_identities_tsv", lambda: ({}, {}))
    monkeypatch.setattr(td, "read_host", lambda record, ids: {})
    monkeypatch.setattr(td, "compare", lambda *a: td.Report())
    assert td.main([]) == 0
    assert capsys.readouterr().out == ""

    def drifted(*a):
        r = td.Report()
        r.diff("system.yaml general owner", "operator", "alice")
        return r
    monkeypatch.setattr(td, "compare", drifted)
    assert td.main([]) == 1
    assert capsys.readouterr().out == "system.yaml general owner: record operator, Host <operator>\n"

    def broken(record, ids):
        raise RuntimeError("hops truenas call pool.query failed")
    monkeypatch.setattr(td, "read_host", broken)
    assert td.main([]) == 2


def test_read_host_sends_one_batch_and_sorts_its_answers():
    record = {"storage": {"datasets": {"tank/a": {"permissions": {"paths": {"sub": {}}}}}}}
    sent = []

    def batch(calls):
        sent.append(calls)
        answers = []
        for c in calls:
            path = (c.get("params") or [None])[0]
            if path == "/mnt/tank/a/sub":
                answers.append({**c, "error": "TrueNAS filesystem.stat: ENOENT: [ENOENT] Path /mnt/tank/a/sub not found"})
            else:
                answers.append({**c, "result": {"from": c["method"], "path": path}})
        return answers

    host = td.read_host(record, IDS, batch=batch)
    assert len(sent) == 1
    assert [c["method"] for c in sent[0][:len(td.METHODS)]] == list(td.METHODS)
    assert host["pool.query"] == {"from": "pool.query", "path": None}
    assert host["stat"] == {"/mnt/tank/a": {"from": "filesystem.stat", "path": "/mnt/tank/a"}, "/mnt/tank/a/sub": None}
    assert host["acl"]["/mnt/tank/a/sub"] is None


def test_read_host_fails_on_an_error_that_is_not_a_missing_path():
    def refused(calls):
        return [{**c, "error": "refused: not on the allowlist"} if c["method"] == "disk.query" else {**c, "result": []}
                for c in calls]
    with pytest.raises(RuntimeError, match="disk.query"):
        td.read_host({"storage": {}}, IDS, batch=refused)

    def short(calls):
        return []
    with pytest.raises(RuntimeError, match="answered 0 of"):
        td.read_host({"storage": {}}, IDS, batch=short)


def test_share_acl_is_compared_by_login_and_permission():
    rec = {"smb_shares": {"a": {"path": "/mnt/a", "share_acl": ["operator", "kiosk read"]},
                          "b": {"path": "/mnt/b", "share_acl": ["operator"]},
                          "c": {"path": "/mnt/c", "share_acl": ["operator"]}}}

    def ace(uid, perm, kind="ALLOWED"):
        return {"ae_who_id": {"id_type": "USER", "id": uid}, "ae_who_str": None, "ae_perm": perm, "ae_type": kind}

    host = {"smb.config": {}, "nfs.config": {}, "sharing.nfs.query": [],
            "sharing.smb.query": [smb_share("a"), smb_share("b"), smb_share("c")],
            "user.query": [{"uid": 1000, "username": "alice"}, {"uid": 1014, "username": "kiosk"}], "group.query": [],
            "share_acl": {"a": {"share_acl": [ace(1014, "READ"), ace(1000, "FULL")]},
                          "b": {"share_acl": [ace(1000, "FULL"), ace(1014, "CHANGE"), ace(77, "FULL", "DENIED")]}}}
    r = td.Report()
    td.check_sharing(rec, host, IDS, r)
    assert lines(r) == [
        "sharing.yaml smb_shares.b share_acl: record [<operator>], Host [<operator>, kiosk change, id 77 (denied)]",
        "sharing.yaml smb_shares.c share_acl: in the record, not on the Host"]
    assert r.unchecked == []


def test_read_host_asks_for_the_acl_of_each_share_that_declares_one():
    record = {"storage": {}, "sharing": {"smb_shares": {"a": {"share_acl": ["operator"]}, "b": {}}}}
    sent = []

    def batch(calls):
        sent.extend(calls)
        return [{**c, "result": {"share_acl": []}} for c in calls]

    host = td.read_host(record, IDS, batch=batch)
    assert [c["params"] for c in sent if c["method"] == "sharing.smb.getacl"] == [[{"share_name": "a"}]]
    assert host["share_acl"] == {"a": {"share_acl": []}}


def test_the_boot_pool_is_compared_from_boot_get_state():
    mirror = [{"type": "MIRROR", "children": [{}, {}]}]
    host = {"pool.query": [], "disk.query": [], "pool.dataset.query": [], "pool.snapshottask.query": [],
            "pool.scrub.query": [], "stat": {}, "acl": {},
            "boot.get_state": {"name": "boot-pool", "topology": {"data": mirror, "spare": []}}}
    rec = {"pools": {"boot-pool": {"topology": {"data": {"vdevs": 1, "type": "MIRROR", "width": 3}}}}}
    r = td.Report()
    td.check_storage(rec, host, IDS, r)
    assert lines(r) == ["storage.yaml pools.boot-pool topology.data.width: record 3, Host 2"]
    assert r.unchecked == []


def test_commands_are_compared_by_fingerprint():
    r = td.Report()
    td.diff_command(r, "a", {"command": "sh /x start"}, td.fingerprint("sh /x start"))
    td.diff_command(r, "b", {"command": "sh /x start"}, td.fingerprint("sh /x stop"))
    td.diff_command(r, "c", {"command_sha256": td.fingerprint("smart")[17:29]}, td.fingerprint("smart"))
    td.diff_command(r, "d", {}, td.fingerprint("anything"))
    assert [f.where for f in r.drift] == ["b"]
    assert "sh /x" not in r.drift[0].message
    assert [(f.where, f.message) for f in r.unchecked] == [("d", "the record declares no command")]


def test_sudo_commands_and_ssh_login_groups_are_compared():
    user = {"username": "agent", "uid": 1001, "group": {"bsdgrp_group": "agent"}, "groups": [], "home": "/home/agent",
            "shell": "/usr/bin/bash", "smb": False, "password_disabled": True, "sshpubkey": None, "locked": False,
            "full_name": "", "sudo_commands_nopasswd": [td.fingerprint("/usr/bin/docker")]}
    host = ident_host(users=[user], groups=[{"group": "agent", "gid": 1001}])
    rec = {"users": {"agent": {"uid": 1001, "group": "agent", "home": "/home/agent", "shell": "/usr/bin/bash",
                               "password_disabled": True, "sudo_nopasswd": ["/usr/bin/docker", "/usr/bin/midclt"]}},
           "groups": {"agent": {"gid": 1001}}}
    r = td.Report()
    td.check_identities(rec, host, IDS, r, ({}, {}))
    assert [f.where for f in r.drift] == ["identities.yaml users.agent sudo_nopasswd"]
    assert "/usr/bin" not in r.drift[0].message and r.unchecked == []
