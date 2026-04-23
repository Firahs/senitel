#!/usr/bin/env python3
"""Shared helpers for Senitel bot and monitor."""

from __future__ import annotations

import html
import json
import os
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

try:
    import geoip2.database  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    geoip2 = None
else:  # pragma: no cover - optional dependency
    geoip2 = geoip2.database

CONFIG_PATH_CANDIDATES = (
    Path(os.environ.get("SENITEL_CONFIG", "/opt/senitel/config.env")),
    Path(__file__).resolve().with_name("config.env"),
)

DEFAULT_CONFIG: Dict[str, Any] = {
    "BOT_TOKEN": "",
    "CHAT_ID": "",
    "EVE_LOG": "/var/log/suricata/eve.json",
    "BLOCKED_IPS_FILE": "/opt/senitel/blocked_ips.json",
    "LOG_FILE": "/opt/senitel/bot.log",
    "MONITOR_LOG_FILE": "/opt/senitel/monitor.log",
    "MONITOR_OFFSET_FILE": "/opt/senitel/monitor.offset",
    "SURICATA_RULES_FILE": "/var/lib/suricata/rules/local.rules",
    "SURICATA_SERVICE": "suricata",
    "MONITOR_SERVICE": "senitel-monitor",
    "BOT_SERVICE": "senitel-bot",
    "FAIL2BAN_SERVICE": "fail2ban",
    "ALERT_BATCH_WINDOW": 5,
    "BAN_DURATION": 86400,
    "HEALTH_CHECK_INTERVAL": 60,
    "BLOCK_THRESHOLD": 5,
    "ALERT_SEVERITY": "1,2,3",
    "GEOIP_DB_PATH": "/usr/share/GeoIP/GeoLite2-Country.mmdb",
    "WHITELIST_IPS": "127.0.0.1,192.168.0.1,192.168.0.110",
    "LOCAL_IP_REFRESH_INTERVAL": 60,
}


@dataclass(frozen=True)
class ServiceStatus:
    name: str
    active: bool
    state: str


def _parse_value(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1]
    return value


def read_env_file(path: Path) -> Dict[str, str]:
    config: Dict[str, str] = {}
    if not path.exists():
        return config
    for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        config[key.strip()] = _parse_value(value)
    return config


def load_config() -> Dict[str, Any]:
    config: Dict[str, Any] = dict(DEFAULT_CONFIG)
    for candidate in CONFIG_PATH_CANDIDATES:
        config.update(read_env_file(candidate))

    config["BOT_TOKEN"] = str(config.get("BOT_TOKEN", os.environ.get("BOT_TOKEN", "")))
    config["CHAT_ID"] = str(config.get("CHAT_ID", os.environ.get("CHAT_ID", "")))
    config["EVE_LOG"] = str(config.get("EVE_LOG", os.environ.get("EVE_LOG", DEFAULT_CONFIG["EVE_LOG"])))
    config["BLOCKED_IPS_FILE"] = str(config.get("BLOCKED_IPS_FILE", DEFAULT_CONFIG["BLOCKED_IPS_FILE"]))
    config["LOG_FILE"] = str(config.get("LOG_FILE", DEFAULT_CONFIG["LOG_FILE"]))
    config["MONITOR_LOG_FILE"] = str(config.get("MONITOR_LOG_FILE", DEFAULT_CONFIG["MONITOR_LOG_FILE"]))
    config["MONITOR_OFFSET_FILE"] = str(config.get("MONITOR_OFFSET_FILE", DEFAULT_CONFIG["MONITOR_OFFSET_FILE"]))
    config["SURICATA_RULES_FILE"] = str(config.get("SURICATA_RULES_FILE", DEFAULT_CONFIG["SURICATA_RULES_FILE"]))
    config["SURICATA_SERVICE"] = str(config.get("SURICATA_SERVICE", DEFAULT_CONFIG["SURICATA_SERVICE"]))
    config["MONITOR_SERVICE"] = str(config.get("MONITOR_SERVICE", DEFAULT_CONFIG["MONITOR_SERVICE"]))
    config["BOT_SERVICE"] = str(config.get("BOT_SERVICE", DEFAULT_CONFIG["BOT_SERVICE"]))
    config["FAIL2BAN_SERVICE"] = str(config.get("FAIL2BAN_SERVICE", DEFAULT_CONFIG["FAIL2BAN_SERVICE"]))
    config["GEOIP_DB_PATH"] = str(config.get("GEOIP_DB_PATH", DEFAULT_CONFIG["GEOIP_DB_PATH"]))
    config["WHITELIST_IPS"] = str(config.get("WHITELIST_IPS", DEFAULT_CONFIG["WHITELIST_IPS"]))

    for key in (
        "ALERT_BATCH_WINDOW",
        "BAN_DURATION",
        "HEALTH_CHECK_INTERVAL",
        "BLOCK_THRESHOLD",
        "LOCAL_IP_REFRESH_INTERVAL",
    ):
        try:
            config[key] = int(config.get(key, DEFAULT_CONFIG[key]))
        except (TypeError, ValueError):
            config[key] = int(DEFAULT_CONFIG[key])

    alert_severity = config.get("ALERT_SEVERITY", DEFAULT_CONFIG["ALERT_SEVERITY"])
    if isinstance(alert_severity, str):
        config["ALERT_SEVERITY"] = [
            int(item)
            for item in alert_severity.split(",")
            if item.strip().isdigit()
        ] or [1, 2]
    elif isinstance(alert_severity, Iterable):
        config["ALERT_SEVERITY"] = [int(item) for item in alert_severity]
    else:
        config["ALERT_SEVERITY"] = [1, 2]

    return config


CONFIG = load_config()
BOT_TOKEN = CONFIG["BOT_TOKEN"]
CHAT_ID = CONFIG["CHAT_ID"]
EVE_LOG = CONFIG["EVE_LOG"]
BLOCKED_IPS_FILE = CONFIG["BLOCKED_IPS_FILE"]
LOG_FILE = CONFIG["LOG_FILE"]
MONITOR_LOG_FILE = CONFIG["MONITOR_LOG_FILE"]
MONITOR_OFFSET_FILE = CONFIG["MONITOR_OFFSET_FILE"]
SURICATA_RULES_FILE = CONFIG["SURICATA_RULES_FILE"]
SURICATA_SERVICE = CONFIG["SURICATA_SERVICE"]
MONITOR_SERVICE = CONFIG["MONITOR_SERVICE"]
BOT_SERVICE = CONFIG["BOT_SERVICE"]
FAIL2BAN_SERVICE = CONFIG["FAIL2BAN_SERVICE"]
ALERT_BATCH_WINDOW = CONFIG["ALERT_BATCH_WINDOW"]
BAN_DURATION = CONFIG["BAN_DURATION"]
HEALTH_CHECK_INTERVAL = CONFIG["HEALTH_CHECK_INTERVAL"]
BLOCK_THRESHOLD = CONFIG["BLOCK_THRESHOLD"]
ALERT_SEVERITY = CONFIG["ALERT_SEVERITY"]
GEOIP_DB_PATH = CONFIG["GEOIP_DB_PATH"]
WHITELIST_IPS = {
    item.strip()
    for item in str(CONFIG.get("WHITELIST_IPS", "")).split(",")
    if item.strip()
}
LOCAL_IP_REFRESH_INTERVAL = CONFIG["LOCAL_IP_REFRESH_INTERVAL"]


def escape_html(text: Any) -> str:
    return html.escape(str(text), quote=False)


def ensure_parent_dir(path: str | Path) -> None:
    Path(path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def load_json_file(path: str | Path, default: Any) -> Any:
    file_path = Path(path)
    try:
        return json.loads(file_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json_file(path: str | Path, data: Any) -> None:
    file_path = Path(path)
    ensure_parent_dir(file_path)
    file_path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def run_command(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, check=False)


def service_status(name: str) -> ServiceStatus:
    result = run_command(["systemctl", "is-active", name])
    state = result.stdout.strip() or result.stderr.strip() or "unknown"
    return ServiceStatus(name=name, active=state == "active", state=state)


def iptables_delete_rule(ip: str) -> bool:
    result = subprocess.run(
        ["iptables", "-D", "INPUT", "-s", ip, "-j", "DROP"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0


def iptables_add_rule(ip: str) -> bool:
    result = subprocess.run(
        ["iptables", "-I", "INPUT", "-s", ip, "-j", "DROP"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0


def format_duration(seconds: int) -> str:
    seconds = max(0, int(seconds))
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, remaining_seconds = divmod(remainder, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if remaining_seconds and not days:
        parts.append(f"{remaining_seconds}s")
    return " ".join(parts) or "0s"


def flag_from_country_code(code: str | None) -> str:
    if not code or len(code) != 2:
        return ""
    code = code.upper()
    base = 127397
    try:
        return chr(ord(code[0]) + base) + chr(ord(code[1]) + base)
    except Exception:
        return ""


_geoip_reader = None


def lookup_country_label(ip: str, database_path: str | Path | None = None) -> str:
    if geoip2 is None:
        return ""
    path = Path(database_path or CONFIG["GEOIP_DB_PATH"])
    if not path.exists():
        return ""

    global _geoip_reader
    try:
        if _geoip_reader is None:
            _geoip_reader = geoip2.Reader(str(path))
        response = _geoip_reader.country(ip)
        country = response.country
        if not country or not country.iso_code:
            return ""
        flag = flag_from_country_code(country.iso_code)
        if flag and country.name:
            return f"{flag} {country.name}"
        return country.name or country.iso_code
    except Exception:
        return ""


def read_offset(path: str | Path) -> int:
    try:
        return int(Path(path).read_text(encoding="utf-8").strip())
    except (FileNotFoundError, ValueError):
        return 0


def write_offset(path: str | Path, offset: int) -> None:
    file_path = Path(path)
    ensure_parent_dir(file_path)
    file_path.write_text(str(int(offset)), encoding="utf-8")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
