"""Tests for the pure parts of apply: apps.yaml, URL templates, the key merge and redaction."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("apply", str(HERE / "apply"))
spec = importlib.util.spec_from_loader("apply", loader)
apply = importlib.util.module_from_spec(spec)
sys.modules["apply"] = apply
loader.exec_module(apply)


def test_apps_yaml_loads_and_every_url_expands():
    apps = apply.load_apps()
    assert {"argosy", "retroarch", "ppsspp", "dolphin", "armsx2", "azahar"} <= apps.keys()
    for app in apps.values():
        assert "{" not in app.url and app.url.startswith("https://")
        assert app.url.endswith(".apk")


def test_url_templates():
    assert apply.expand_url("x/{version_bare}/y", "v1.22.2") == "x/1.22.2/y"
    assert apply.expand_url("x/{version_underscored}/y", "v1.20.4") == "x/1_20_4/y"
    assert apply.expand_url("x/{version}/y-{version}", "2609b") == "x/2609b/y-2609b"


def test_every_app_has_a_renovate_line_before_version_and_sha256():
    lines = (HERE / "apps.yaml").read_text().splitlines()
    versions = [i for i, l in enumerate(lines) if l.startswith("    version: ")]
    assert versions
    for i in versions:
        comment = i - 1
        while lines[comment].startswith("    # ") and not lines[comment].startswith("    # renovate:"):
            comment -= 1
        assert lines[comment].startswith("    # renovate: datasource=")
        assert lines[i + 1].startswith("    sha256: ")


def test_set_sha256_changes_only_that_app():
    text = (HERE / "apps.yaml").read_text()
    new = apply.set_sha256(text, "dolphin", "a" * 64)
    assert apply.yaml.safe_load(new)["apps"]["dolphin"]["sha256"] == "a" * 64
    assert new.count("a" * 64) == 1
    assert new.replace("a" * 64, apply.load_apps()["dolphin"].sha256) == text


def test_set_sha256_unknown_app():
    with pytest.raises(apply.ApplyError):
        apply.set_sha256("apps:\n", "nope", "a" * 64)


def test_merge_replaces_declared_keeps_others_and_appends_missing():
    device = 'video_driver = "gl"\ncheevos_username = "someone"\n# a comment\nautosave_interval = "0"\n'
    declared = '# declared\nvideo_driver = "vulkan"\nautosave_interval = "10"\ncloud_sync_enable = "false"\n'
    out = apply.merge(device, declared)
    assert apply.parse(out) == {
        "video_driver": '"vulkan"', "cheevos_username": '"someone"',
        "autosave_interval": '"10"', "cloud_sync_enable": '"false"',
    }
    assert "# a comment" in out and "# declared" not in out


def test_merge_is_idempotent_and_drops_duplicate_keys():
    declared = 'a = "1"\n'
    once = apply.merge('a = "0"\nb = "x"\na = "2"\n', declared)
    assert once == 'a = "1"\nb = "x"\n'
    assert apply.merge(once, declared) == once


def test_merge_into_empty_file():
    assert apply.parse(apply.merge("", 'a = "1"\n')) == {"a": '"1"'}


def test_redact_drops_credential_keys():
    text, dropped = apply.redact('[General]\nRAToken = abc\nGFXBackend = Vulkan\ncheevos_password = "x"\n')
    assert "abc" not in text and '"x"' not in text and "GFXBackend = Vulkan" in text and "[General]" in text
    assert dropped == ["RAToken", "cheevos_password"]


def test_declared_retroarch_files_parse_and_hold_no_credentials():
    files = [p for p in (HERE / "retroarch").rglob("*") if p.suffix in apply.MERGED]
    assert files
    for p in files:
        keys = apply.parse(p.read_text())
        assert keys, p
        assert not [k for k in keys if apply.SECRET_KEY.search(k)], p


def test_fetch_sends_its_own_user_agent(tmp_path, monkeypatch):
    """ppsspp.org answers Python's default User-Agent with 403."""
    import io
    seen = {}

    def fake_urlopen(request, timeout):
        seen["ua"] = request.get_header("User-agent")
        return io.BytesIO(b"apk")

    monkeypatch.setattr(apply, "CACHE", tmp_path)
    monkeypatch.setattr(apply.urllib.request, "urlopen", fake_urlopen)
    app = apply.App("x", "p", "1", "a" * 64, "https://example.invalid/x.apk")
    assert apply.fetch(app).read_bytes() == b"apk"
    assert seen["ua"] == apply.USER_AGENT


def test_declared_directories_are_the_absolute_directory_keys():
    cfg = ('savefile_directory = "/s/RetroArch/saves"\nvideo_driver = "vulkan"\nx_directory = "default"\n'
           'log_dir = "/s/RetroArch/logs"\ncheat_database_path = "/s/RetroArch/cheats"\ninput_overlay = "/s/o.cfg"\n')
    assert apply.declared_directories(cfg) == ["/s/RetroArch/saves", "/s/RetroArch/logs", "/s/RetroArch/cheats"]


def test_retroarch_paths_all_live_under_one_root():
    cfg = (HERE / "retroarch" / "retroarch.cfg").read_text()
    dirs = apply.declared_directories(cfg)
    assert len(dirs) >= 13 and all(d.startswith("/storage/emulated/0/RetroArch/") for d in dirs)
    for preset in (HERE / "retroarch" / "config").rglob("*.slangp"):
        assert '#reference "/storage/emulated/0/RetroArch/shaders/shaders_slang/' in preset.read_text(), preset


def test_redact_drops_device_identifiers():
    text, dropped = apply.redact("[Analytics]\nID = f00\n[General]\nWirelessMac = 00:17\nISOPath0 = x\n")
    assert dropped == ["ID", "WirelessMac"] and "ISOPath0 = x" in text


def test_merge_respects_ini_sections():
    device = "[GCPad1]\nDevice = Android/1/Pad\nButtons/A = `old`\n[GCPad2]\nDevice = Android/1/Pad\n"
    declared = "[GCPad1]\nButtons/A = `Button A`\nButtons/B = `Button X`\n[Hotkeys]\nDevice = Android/1/Pad\n"
    out = apply.merge(device, declared)
    assert out == (
        "[GCPad1]\nDevice = Android/1/Pad\nButtons/A = `Button A`\nButtons/B = `Button X`\n"
        "[GCPad2]\nDevice = Android/1/Pad\n"
        "[Hotkeys]\nDevice = Android/1/Pad\n"
    )
    assert apply.merge(out, declared) == out


def test_merge_appends_new_keys_to_the_last_line_of_their_section():
    device = "[Core]\nA = 1\n\n[Next]\nB = 2\n"
    assert apply.merge(device, "[Core]\nC = 3\n") == "[Core]\nA = 1\nC = 3\n\n[Next]\nB = 2\n"


def test_redact_json_drops_credential_keys_at_any_depth():
    import json
    text, dropped = apply.redact_json('{"global": {"renderer": "vulkan", "achievementsToken": "x"}, "token": 1}')
    assert json.loads(text) == {"global": {"renderer": "vulkan"}}
    assert sorted(dropped) == ["achievementsToken", "token"]


# RetroArch's folder name for each core Argosy launches (its save, state and config folders use it).
CORE_FOLDERS = {
    "mesen": "Mesen", "bsnes": "bsnes", "mupen64plus_next_gles3": "Mupen64Plus-Next", "gambatte": "Gambatte",
    "mgba": "mGBA", "melondsds": "melonDS DS", "mednafen_psx_hw": "Beetle PSX HW",
    "genesis_plus_gx": "Genesis Plus GX", "picodrive": "PicoDrive", "mednafen_saturn": "Beetle Saturn",
    "flycast": "Flycast", "fbneo": "FinalBurn Neo", "mednafen_pce_fast": "Beetle PCE Fast",
}


def test_every_argosy_platform_names_an_installed_app_and_a_configured_core():
    import json
    doc = json.loads((HERE / "device" / "argosy" / "argosy-settings.json").read_text())
    packages = {a.package for a in apply.load_apps().values()}
    rows = doc["platform_setup"]["platforms"]
    assert len({(r["slug"], r["fs_slug"]) for r in rows}) == len(rows)
    for row in rows:
        config = row["config"]
        assert config["package_name"] in packages, row
        if config["package_name"] == "com.retroarch.aarch64":
            folder = HERE / "retroarch" / "config" / CORE_FOLDERS[config["core_name"]]
            assert folder.is_dir(), row


def test_declared_device_files_hold_no_credentials_or_device_ids():
    files = [p for p in (HERE / "device").rglob("*") if p.is_file()]
    assert files
    for p in files:
        if p.suffix == ".json":
            assert apply.redact_json(p.read_text())[1] == [], p
        else:
            assert apply.redact(p.read_text())[1] == [], p
