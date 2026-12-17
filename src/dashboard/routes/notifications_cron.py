"""Notifications and cron config API routes — /api/notifications/* and /api/cron/*.

Extracted from dashboard/app.py (router split R5).
Mounts via: app.include_router(notifications_cron_router)
"""

import logging
from pathlib import Path
from typing import Any, Dict, Optional

import yaml
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from augur.consensus_display import shown_score
from augur.config import get_config, save_config, set_config
from augur.i18n import t
from augur.secret_fields import merge_settings, redact

logger = logging.getLogger(__name__)

# Legacy location (pre-v15.0.1): <package parent>/config/notifications.yaml,
# i.e. inside the source tree / site-packages. Never written (the file holds
# bot tokens); since v15.1 it is copied once to the data dir and the user is
# told to delete it.
_LEGACY_CONFIG_DIR = Path(__file__).parent.parent.parent / "config"
_legacy_notice_logged = False


def _legacy_notifications_file() -> Path:
    return _LEGACY_CONFIG_DIR / "notifications.yaml"


def _read_yaml(path: Path) -> Optional[Dict[str, Any]]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _load_notifications() -> Dict[str, Any]:
    """Stored notification settings (with secrets).

    ``<data dir>/notifications.yaml`` first. If it does not exist but the
    legacy file does, the legacy content is copied to the data dir (0600)
    once; the legacy file itself is never modified. Falls back to the
    ``notifications`` section of config.yaml.
    """
    global _legacy_notice_logged
    current = _notifications_file()
    legacy = _legacy_notifications_file()
    if legacy.exists() and not _legacy_notice_logged:
        _legacy_notice_logged = True
        logger.warning(
            "Old notification settings file found at %s (it may contain bot tokens). "
            "Settings now live in %s; delete the old file.", legacy, current)
    if current.exists():
        data = _read_yaml(current)
        if data is not None:
            # config.yaml may hold fields saved before the two were kept in
            # step; the file wins where both have a value
            section = get_config().get("notifications")
            return merge_settings(section if isinstance(section, dict) else {}, data)
    elif legacy.exists():
        data = _read_yaml(legacy)
        if data is not None:
            _write_secret_yaml(current, data)
            logger.warning("Copied %s to %s (mode 0600).", legacy, current)
            return data
    stored = get_config().get("notifications") or {}
    return stored if isinstance(stored, dict) else {}


def sync_notifications_file(data: Dict[str, Any]) -> None:
    """Write ``data`` to ``<data dir>/notifications.yaml`` (0600); used when
    the settings page saves notifications through ``/api/config/import``."""
    _write_secret_yaml(_notifications_file(), data)


def _notifications_file() -> Path:
    """``<data dir>/notifications.yaml`` (holds secrets; written mode 0600)."""
    from augur.data_dir import get_data_dir
    return get_data_dir() / "notifications.yaml"


def _write_secret_yaml(path: Path, data: Any) -> None:
    """Write ``data`` as YAML readable only by the owner (0600)."""
    import os
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(yaml.dump(data, allow_unicode=True))
    try:
        os.chmod(path, 0o600)  # an existing file keeps its old mode on open()
    except OSError:
        pass

router = APIRouter()


# ---- Request models ----

class NotificationTestBody(BaseModel):
    channel: str  # telegram, slack, wechat, lark


class CronConfigBody(BaseModel):
    """Request body for cron config update."""
    schedule: Optional[Dict[str, Any]] = None
    notifications: Optional[Dict[str, Any]] = None


# ---- Notifications ----

@router.post("/api/notifications/test", summary="发送测试通知")
async def api_notifications_test(body: NotificationTestBody):
    """Test notification channel by sending a test message."""
    channel = body.channel.lower()
    if channel not in ("telegram", "slack", "wechat", "lark"):
        raise HTTPException(status_code=400, detail=f"Unsupported channel: {channel}")

    config = get_config()
    notifications = config.get("notifications") or {}

    if channel == "telegram":
        token = notifications.get("telegram_token", "")
        chat_id = notifications.get("telegram_chat_id", "")
        if not token or not chat_id:
            return {"status": "error", "detail": "请先配置 Telegram Bot Token 和 Chat ID"}
        try:
            from augur.bots.telegram_bot import send_message
            send_message(token, chat_id, "Augur 测试通知: 通道配置成功!")
            return {"status": "ok", "detail": "Telegram 测试消息已发送"}
        except ImportError:
            try:
                import json as _json
                import urllib.request
                url = f"https://api.telegram.org/bot{token}/sendMessage"
                data = _json.dumps({"chat_id": chat_id, "text": "Augur 测试通知: 通道配置成功!"}).encode()
                req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    if resp.status == 200:
                        return {"status": "ok", "detail": "Telegram 测试消息已发送"}
            except Exception as e:
                return {"status": "error", "detail": f"发送失败: {e}"}
        except Exception as e:
            return {"status": "error", "detail": f"发送失败: {e}"}
    elif channel == "slack":
        webhook = notifications.get("slack_webhook", "")
        if not webhook:
            return {"status": "error", "detail": "请先配置 Slack Webhook URL"}
        try:
            import json as _json
            import urllib.request
            data = _json.dumps({"text": "Augur 测试通知: Slack 通道配置成功!"}).encode()
            req = urllib.request.Request(webhook, data=data, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    return {"status": "ok", "detail": "Slack 测试消息已发送"}
        except Exception as e:
            return {"status": "error", "detail": f"发送失败: {e}"}
    elif channel == "lark":
        webhook = notifications.get("lark_webhook", "")
        if not webhook:
            return {"status": "error", "detail": "请先配置飞书 Webhook URL"}
        try:
            import json as _json
            import urllib.request
            data = _json.dumps({"msg_type": "text", "content": {"text": "Augur 测试通知: 飞书通道配置成功!"}}).encode()
            req = urllib.request.Request(webhook, data=data, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    return {"status": "ok", "detail": "飞书测试消息已发送"}
        except Exception as e:
            return {"status": "error", "detail": f"发送失败: {e}"}
    elif channel == "wechat":
        return {"status": "error", "detail": "微信通知需要企业微信配置，请参考文档"}

    return {"status": "error", "detail": "测试失败"}


@router.post("/api/notifications/config", summary="保存通知配置")
async def api_notifications_config_save(request: Request):
    """Save notification configuration to <data dir>/notifications.yaml (0600).

    The body is merged into the stored settings (v15.1): omitted fields keep
    their value, and a secret field (token, webhook, key ...) that is blank,
    null or the ``{"set": true}`` status read from GET keeps the stored
    secret; ``{"set": false}`` clears it.
    """
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Expected a JSON object")
    merged = merge_settings(_load_notifications(), body)
    _write_secret_yaml(_notifications_file(), merged)
    set_config("notifications", merged)
    save_config()
    return {"status": "ok", "message": "通知配置已保存"}


@router.get("/api/notifications/config", summary="获取通知配置")
async def api_notifications_config_get(request: Request):
    """Read notification configuration. Secrets come back as
    ``{"set": true, "last4": ...}``, never as values (v15.1)."""
    from dashboard.deps import request_lang
    out: Dict[str, Any] = {"status": "ok", "config": redact(_load_notifications())}
    if _legacy_notifications_file().exists():
        out["legacy_notice"] = t("dashboard.notifications_legacy_file", request_lang(request))
    return out


# ---- Cron ----

@router.get("/api/cron/config", summary="获取定时监控配置")
async def api_get_cron_config():
    """返回当前 cron 配置 (schedule + notifications sections from watchlist.yaml)"""
    from augur.cron import load_watchlist
    config = load_watchlist()
    return {
        "status": "ok",
        "schedule": config.get("schedule", {}),
        "notifications": redact(config.get("notifications", {})),
    }


@router.put("/api/cron/config", summary="更新定时监控配置")
async def api_put_cron_config(body: CronConfigBody):
    """更新 schedule/notifications sections in watchlist.yaml (notifications merged;
    secret placeholders keep the stored secret, v15.1)"""
    from augur.cron import load_watchlist, save_watchlist
    config = load_watchlist()
    if body.schedule is not None:
        config["schedule"] = body.schedule
    if body.notifications is not None:
        # merged: the page sends back the redacted secrets it read (v15.1)
        config["notifications"] = merge_settings(config.get("notifications") or {},
                                                 body.notifications)
    save_watchlist(config)
    return {
        "status": "ok",
        "message": "定时监控配置已更新",
        "schedule": config.get("schedule", {}),
        "notifications": redact(config.get("notifications", {})),
    }


@router.post("/api/cron/run-now", summary="立即执行一次监控分析")
def api_cron_run_now():
    """触发一次 watchlist 分析并返回结果"""
    from augur.cron import run_watchlist_analysis
    try:
        results = run_watchlist_analysis()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"分析执行失败: {e}")
    serialized = []
    for r in results:
        consensus = r.get("consensus")
        item = {"ticker": r.get("ticker", ""), "message": r.get("message", "")}
        if consensus is not None:
            item["signal"] = consensus.signal.value if hasattr(consensus, "signal") else ""
            item["score"] = shown_score(consensus.score, consensus.signal)[0] if hasattr(consensus, "score") else 0
            item["confidence"] = round(consensus.confidence, 2) if hasattr(consensus, "confidence") else 0
            from augur.consensus_display import consensus_withheld
            # When set, score is the engine's 5.0 placeholder, not a reading.
            item["consensus_withheld"] = consensus_withheld(consensus)
        serialized.append(item)
    return {"status": "ok", "count": len(serialized), "results": serialized}
