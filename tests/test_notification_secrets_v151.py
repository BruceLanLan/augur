# -*- coding: utf-8 -*-
"""v15.1: settings GET endpoints never return secret values.

- ``/api/notifications/config`` and ``/api/cron/config`` return a secret as
  ``{"set": true, "last4": ...}``; ``/api/config`` keeps its ``***`` mask
  (now also for webhook URLs, short values and nested key maps);
  ``/api/config/export`` redacts unless ``?include_secrets=1``.
- Writes keep the stored secret when the field is omitted, blank or the
  status object read back; ``{"set": false}`` clears it.
- The pre-v15.0.1 ``<package>/config/notifications.yaml`` is copied once to
  the data dir (0600), never written, and the GET carries a notice.
"""

import json
import logging
import os
import stat

import pytest
import yaml

TG = "123456789:AAH-sentinel-telegram-token-zzzz"
SLACK = "https://hooks.slack.com/services/T000/B000/sentinelSlackHook"
LARK = "https://open.feishu.cn/open-apis/bot/v2/hook/sentinel-lark-0000"
FINN = "sentinel-finnhub-key-123456"


@pytest.fixture
def env(tmp_path, monkeypatch):
    data = tmp_path / "data"
    legacy = tmp_path / "legacy_config"
    monkeypatch.setenv("AUGUR_DATA_DIR", str(data))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    import augur.config as cfg
    cfg.reset_config() if hasattr(cfg, "reset_config") else None
    import dashboard.routes.notifications_cron as nc
    monkeypatch.setattr(nc, "_LEGACY_CONFIG_DIR", legacy)
    monkeypatch.setattr(nc, "_legacy_notice_logged", False, raising=False)
    import augur.cron as cron
    monkeypatch.setattr(cron, "WATCHLIST_PATH", tmp_path / "watchlist.yaml", raising=False)
    from fastapi.testclient import TestClient
    from dashboard.app import app
    yield {"client": TestClient(app), "data": data, "legacy": legacy, "tmp": tmp_path}
    if hasattr(cfg, "reset_config"):
        cfg.reset_config()


def _no_secret(body):
    text = json.dumps(body)
    for s in (TG, SLACK, LARK, FINN):
        assert s not in text, s
        assert s[:-4] not in text


def test_redact_and_merge_units():
    from augur.secret_fields import merge_settings, redact, restore_secrets
    r = redact({"telegram_token": TG, "telegram_chat_id": "42", "short_token": "abc",
                "telegram": {"token": TG, "enabled": True},
                "datasource_keys": {"finnhub": FINN}, "webhook": {"url": SLACK},
                "empty_token": ""})
    assert r["telegram_token"] == {"set": True, "last4": TG[-4:]}
    assert r["short_token"] == {"set": True}
    assert r["empty_token"] == {"set": False}
    assert r["telegram_chat_id"] == "42"
    assert r["telegram"] == {"token": {"set": True, "last4": TG[-4:]}, "enabled": True}
    assert r["datasource_keys"]["finnhub"]["set"] is True
    assert r["webhook"]["url"]["set"] is True
    _no_secret(r)
    # counters / flags are not credentials
    assert redact({"defaults": {"max_tokens": 4096}, "telegram": {"enabled": True, "token": TG}}) == \
        {"defaults": {"max_tokens": 4096}, "telegram": {"enabled": True, "token": {"set": True, "last4": TG[-4:]}}}
    assert redact({"datasource_keys": {"count": 2}}) == {"datasource_keys": {"count": 2}}

    old = {"telegram_token": TG, "alert_threshold": 5, "telegram": {"token": TG, "enabled": False}}
    m = merge_settings(old, {"alert_threshold": 8, "telegram_token": "",
                             "telegram": {"token": {"set": True, "last4": "zzzz"}, "enabled": True}})
    assert m == {"telegram_token": TG, "alert_threshold": 8, "telegram": {"token": TG, "enabled": True}}
    assert merge_settings(old, {"telegram_token": None})["telegram_token"] == TG
    assert merge_settings(old, {"telegram_token": "***zzzz"})["telegram_token"] == TG
    assert "telegram_token" not in merge_settings(old, {"telegram_token": {"set": False}})
    assert merge_settings(old, {"telegram_token": "new-token"})["telegram_token"] == "new-token"
    # replace semantics for other keys, placeholders restored
    assert restore_secrets(old, {"telegram_token": {"set": True}}) == {"telegram_token": TG}


def test_notifications_get_hides_tokens_and_partial_post_keeps_them(env):
    c, data = env["client"], env["data"]
    assert c.post("/api/notifications/config",
                  json={"telegram_token": TG, "telegram_chat_id": "42", "slack_webhook": SLACK}).status_code == 200
    # signals.html posts only threshold + channel: tokens must survive
    assert c.post("/api/notifications/config",
                  json={"alert_threshold": 8, "alert_channel": "telegram"}).status_code == 200
    stored = yaml.safe_load((data / "notifications.yaml").read_text(encoding="utf-8"))
    assert stored["telegram_token"] == TG and stored["slack_webhook"] == SLACK
    assert stored["alert_threshold"] == 8
    if os.name == "posix":
        assert stat.S_IMODE((data / "notifications.yaml").stat().st_mode) == 0o600
    body = c.get("/api/notifications/config").json()
    _no_secret(body)
    cfg = body["config"]
    assert cfg["telegram_token"] == {"set": True, "last4": TG[-4:]}
    assert cfg["telegram_chat_id"] == "42" and cfg["alert_threshold"] == 8
    # posting back what was read keeps the secrets; blank keeps them too
    c.post("/api/notifications/config", json=dict(cfg, telegram_token="", alert_threshold=9))
    stored = yaml.safe_load((data / "notifications.yaml").read_text(encoding="utf-8"))
    assert stored["telegram_token"] == TG and stored["slack_webhook"] == SLACK
    # explicit clear
    c.post("/api/notifications/config", json={"slack_webhook": {"set": False}})
    stored = yaml.safe_load((data / "notifications.yaml").read_text(encoding="utf-8"))
    assert "slack_webhook" not in stored and stored["telegram_token"] == TG


def test_cron_config_round_trip_keeps_tokens(env):
    c = env["client"]
    from augur.cron import load_watchlist, save_watchlist
    wl = load_watchlist()
    wl["notifications"] = {"alert_threshold": 3,
                           "telegram": {"enabled": True, "token": TG, "chat_id": "42"},
                           "lark": {"enabled": False, "webhook_url": LARK}}
    save_watchlist(wl)
    got = c.get("/api/cron/config").json()
    _no_secret(got)
    notif = got["notifications"]
    assert notif["telegram"]["token"]["set"] is True
    # settings.html: GET, flip flags, PUT the whole object back
    notif["lark"]["enabled"] = True
    notif["alert_threshold"] = 5
    r = c.put("/api/cron/config", json={"schedule": {"cron": "0 9 * * 1-5"}, "notifications": notif})
    assert r.status_code == 200
    _no_secret(r.json())
    saved = load_watchlist()["notifications"]
    assert saved["telegram"]["token"] == TG and saved["lark"]["webhook_url"] == LARK
    assert saved["lark"]["enabled"] is True and saved["alert_threshold"] == 5


def test_config_get_import_export_do_not_leak(env):
    c = env["client"]
    # settings.html saveNotification / saveDatasourceKey send partial sections
    c.post("/api/config/import", json={"notifications": {"telegram_token": TG, "telegram_chat_id": "42"}})
    c.post("/api/config/import", json={"notifications": {"slack_webhook": SLACK}})
    c.post("/api/config/import", json={"datasource_keys": {"finnhub": FINN}})
    full = c.get("/api/config").json()
    _no_secret(full)
    assert full["notifications"]["telegram_token"] == "***" + TG[-4:]
    assert full["notifications"]["slack_webhook"].startswith("***")
    assert full["datasource_keys"]["finnhub"].startswith("***")
    exported = c.get("/api/config/export").json()
    _no_secret(exported)
    # re-importing the redacted export keeps the stored secrets
    assert c.post("/api/config/import", json=exported).status_code == 200
    raw = c.get("/api/config/export?include_secrets=1").json()
    assert raw["notifications"]["telegram_token"] == TG
    assert raw["notifications"]["slack_webhook"] == SLACK
    assert raw["datasource_keys"]["finnhub"] == FINN


# ---- legacy notifications.yaml ----

def _legacy_file(env, content):
    env["legacy"].mkdir(parents=True, exist_ok=True)
    f = env["legacy"] / "notifications.yaml"
    f.write_text(yaml.dump(content), encoding="utf-8")
    os.chmod(f, 0o644)
    return f


def test_legacy_file_migrated_once_with_notice(env, caplog):
    c, data = env["client"], env["data"]
    old = _legacy_file(env, {"telegram_token": TG, "alert_threshold": 7})
    before = old.read_bytes()
    with caplog.at_level(logging.WARNING):
        body = c.get("/api/notifications/config").json()
    new = data / "notifications.yaml"
    assert new.exists()
    if os.name == "posix":
        assert stat.S_IMODE(new.stat().st_mode) == 0o600
        assert stat.S_IMODE(old.stat().st_mode) == 0o644  # old file untouched
    assert old.read_bytes() == before
    assert yaml.safe_load(new.read_text(encoding="utf-8"))["telegram_token"] == TG
    _no_secret(body)
    assert body["config"]["alert_threshold"] == 7
    assert body["legacy_notice"]  # localized text, no path
    assert str(env["legacy"]) not in json.dumps(body)
    assert any("notifications.yaml" in r.getMessage() for r in caplog.records)
    # writes go to the data dir only
    c.post("/api/notifications/config", json={"alert_threshold": 9})
    assert old.read_bytes() == before
    # the notice stays while the old file exists, and goes when it is deleted
    assert c.get("/api/notifications/config").json()["legacy_notice"]
    old.unlink()
    assert not c.get("/api/notifications/config").json().get("legacy_notice")


def test_data_dir_file_wins_over_legacy(env):
    c, data = env["client"], env["data"]
    data.mkdir(parents=True, exist_ok=True)
    (data / "notifications.yaml").write_text(yaml.dump({"alert_threshold": 2}), encoding="utf-8")
    _legacy_file(env, {"alert_threshold": 7, "telegram_token": TG})
    body = c.get("/api/notifications/config").json()
    assert body["config"]["alert_threshold"] == 2
    stored = yaml.safe_load((data / "notifications.yaml").read_text(encoding="utf-8"))
    assert stored == {"alert_threshold": 2}  # not overwritten by the old file
    assert body["legacy_notice"]


def test_legacy_notice_localized(env):
    c = env["client"]
    _legacy_file(env, {"alert_threshold": 7})
    zh = c.get("/api/notifications/config?lang=zh").json()["legacy_notice"]
    en = c.get("/api/notifications/config?lang=en").json()["legacy_notice"]
    assert zh != en and "notifications.yaml" in en


def test_pages_show_the_legacy_notice_as_text():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "src" / "dashboard" / "templates"
    for page in ("settings.html", "signals.html"):
        text = (root / page).read_text(encoding="utf-8")
        assert "showToast(data.legacy_notice" in text, page  # showToast uses textContent


def test_ui_sequence_signals_then_settings_keeps_tokens(env):
    """signals.html saves via /api/notifications/config, settings.html saves
    tokens via /api/config/import: neither may drop what the other stored."""
    c, data = env["client"], env["data"]
    c.post("/api/notifications/config", json={"alert_threshold": 8, "alert_channel": "telegram"})
    c.post("/api/config/import", json={"notifications": {"telegram_token": TG, "telegram_chat_id": "42"}})
    c.post("/api/notifications/config", json={"alert_threshold": 9, "alert_channel": "telegram"})
    from augur.config import get_config
    assert get_config()["notifications"]["telegram_token"] == TG  # read by /api/notifications/test
    stored = yaml.safe_load((data / "notifications.yaml").read_text(encoding="utf-8"))
    assert stored["telegram_token"] == TG and stored["alert_threshold"] == 9
    assert c.get("/api/notifications/config").json()["config"]["telegram_token"]["set"] is True
    # a newer token saved from the settings page wins over the older file copy
    c.post("/api/config/import", json={"notifications": {"telegram_token": TG + "X"}})
    c.post("/api/notifications/config", json={"alert_threshold": 10})
    assert get_config()["notifications"]["telegram_token"] == TG + "X"


def test_settings_import_keeps_fields_only_in_the_data_dir_file(env):
    """v15.1 review: saving one channel through /api/config/import merged
    into config.yaml's section alone and then overwrote
    <data dir>/notifications.yaml, dropping a token that lived only there
    (e.g. copied from the legacy file)."""
    c, data = env["client"], env["data"]
    _legacy_file(env, {"telegram_token": TG, "alert_threshold": 7})
    assert c.get("/api/notifications/config").status_code == 200  # copies the legacy file
    r = c.post("/api/config/import", json={"notifications": {"slack_webhook": SLACK}})
    assert r.status_code == 200
    stored = yaml.safe_load((data / "notifications.yaml").read_text(encoding="utf-8"))
    assert stored["telegram_token"] == TG
    assert stored["alert_threshold"] == 7
    assert stored["slack_webhook"] == SLACK
    body = c.get("/api/notifications/config").json()
    _no_secret(body)
    assert body["config"]["alert_threshold"] == 7
