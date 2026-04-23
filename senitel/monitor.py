#!/usr/bin/env python3
"""Senitel Monitor — watches eve.json and sends Telegram alerts."""

from __future__ import annotations

import json
import logging
import socket
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import requests

from senitel_common import (
    ALERT_BATCH_WINDOW,
    ALERT_SEVERITY,
    BAN_DURATION,
    BLOCKED_IPS_FILE,
    BLOCK_THRESHOLD,
    BOT_TOKEN,
    CHAT_ID,
    EVE_LOG,
    GEOIP_DB_PATH,
    MONITOR_LOG_FILE,
    MONITOR_OFFSET_FILE,
    LOCAL_IP_REFRESH_INTERVAL,
    escape_html,
    format_duration,
    iptables_add_rule,
    iptables_delete_rule,
    load_json_file,
    lookup_country_label,
    read_offset,
    run_command,
    save_json_file,
    WHITELIST_IPS,
    write_offset,
)

# Telegram API IPs — suppress outbound alerts to avoid bot self-alerts
TELEGRAM_API_IPS = {
    "149.154.166.110",
    "149.154.167.110",
    "149.154.168.110",
    "149.154.169.110",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.FileHandler(MONITOR_LOG_FILE), logging.StreamHandler()],
)
log = logging.getLogger(__name__)


def prefer_ipv4_dns() -> None:
    original_getaddrinfo = socket.getaddrinfo

    def getaddrinfo_ipv4_first(host: str, port: Any, family: int = 0, type: int = 0, proto: int = 0, flags: int = 0):
        infos = original_getaddrinfo(host, port, family, type, proto, flags)
        ipv4_infos = [info for info in infos if info[0] == socket.AF_INET]
        return ipv4_infos or infos

    socket.getaddrinfo = getaddrinfo_ipv4_first


prefer_ipv4_dns()

ip_alert_count: defaultdict[str, int] = defaultdict(int)
last_ban_sweep = 0.0
_local_ipv4s_cache: Set[str] = {"127.0.0.1"}
_local_ipv4s_last_refresh = 0.0


def get_local_ipv4_addresses() -> Set[str]:
    local_ips: Set[str] = {"127.0.0.1"}
    result = run_command(["ip", "-4", "-o", "addr", "show"])
    if result.returncode != 0:
        return local_ips

    for line in result.stdout.splitlines():
        parts = line.split()
        if "inet" not in parts:
            continue
        try:
            ip_cidr = parts[parts.index("inet") + 1]
        except (ValueError, IndexError):
            continue
        ip = ip_cidr.split("/", 1)[0]
        if ip:
            local_ips.add(ip)
    return local_ips


def get_local_ipv4_addresses_cached(now: Optional[float] = None) -> Set[str]:
    global _local_ipv4s_cache, _local_ipv4s_last_refresh

    now = now if now is not None else time.time()
    if (
        _local_ipv4s_last_refresh <= 0
        or now - _local_ipv4s_last_refresh >= max(10, LOCAL_IP_REFRESH_INTERVAL)
    ):
        _local_ipv4s_cache = get_local_ipv4_addresses()
        _local_ipv4s_last_refresh = now
    return _local_ipv4s_cache


def alert_keyboard(blocked_ips: Optional[Set[str]] = None) -> Dict[str, Any]:
    keyboard: List[List[Dict[str, str]]] = [
        [
            {"text": "Status", "callback_data": "cmd:status"},
            {"text": "Blocked", "callback_data": "cmd:blocked"},
            {"text": "Health", "callback_data": "cmd:health"},
        ]
    ]
    if blocked_ips:
        for ip in sorted(blocked_ips):
            keyboard.append([{"text": f"Unban {ip}", "callback_data": f"unban:{ip}"}])
    return {"inline_keyboard": keyboard}


def send_telegram(message: str, blocked_ips: Optional[Set[str]] = None) -> None:
    if not BOT_TOKEN:
        log.error("BOT_TOKEN is missing")
        return
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            json={
                "chat_id": CHAT_ID,
                "text": message,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
                "reply_markup": alert_keyboard(blocked_ips),
            },
            timeout=15,
        )
        response.raise_for_status()
    except Exception as exc:
        log.error("Telegram send failed: %s", exc)


def load_blocked_ips() -> Dict[str, Any]:
    data = load_json_file(BLOCKED_IPS_FILE, {})
    return data if isinstance(data, dict) else {}


def save_blocked_ips(data: Dict[str, Any]) -> None:
    save_json_file(BLOCKED_IPS_FILE, data)


def normalize_blocked_entry(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        return {"banned_at": value, "expires_at": None, "reason": "legacy"}
    return {"banned_at": None, "expires_at": None, "reason": None}


def format_alert(event: Dict[str, Any], blocked: bool = False) -> str:
    alert = event.get("alert", {})
    severity = alert.get("severity", "?")
    src_ip = event.get("src_ip", "?")
    dst_ip = event.get("dest_ip", "?")
    dst_port = event.get("dest_port", "?")
    proto = event.get("proto", "?")
    country = lookup_country_label(src_ip, GEOIP_DB_PATH)
    country_text = f" ({escape_html(country)})" if country else ""
    sev_icon = "🔴" if severity == 1 else "🟠" if severity == 2 else "🟡"
    action = "🚫 <b>BLOCKED</b>" if blocked else "🚨 <b>ALERT</b>"

    return (
        f"{action} — Senitel IPS\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 <b>Signature:</b> {escape_html(alert.get('signature', 'N/A'))}\n"
        f"📂 <b>Category:</b> {escape_html(alert.get('category', 'N/A'))}\n"
        f"{sev_icon} <b>Severity:</b> {escape_html(severity)}\n"
        f"🔴 <b>Attacker IP:</b> <code>{escape_html(src_ip)}</code>{country_text}\n"
        f"🎯 <b>Target:</b> {escape_html(dst_ip)}:{escape_html(dst_port)}\n"
        f"🔗 <b>Protocol:</b> {escape_html(proto)}\n"
        f"🕒 <b>Time:</b> {escape_html(event.get('timestamp', 'N/A'))}\n"
        + (f"\n⛔ <b>{escape_html(src_ip)} banned for {escape_html(format_duration(BAN_DURATION))}</b>" if blocked else "")
    )


def format_batch_summary(events: List[Dict[str, Any]], blocked_ips: Set[str]) -> str:
    if not events:
        return ""
    if len(events) == 1:
        return format_alert(events[0], blocked=bool(blocked_ips))

    signatures = Counter(event.get("alert", {}).get("signature", "N/A") for event in events)
    sources = Counter(event.get("src_ip", "unknown") for event in events)
    countries = Counter(
        lookup_country_label(event.get("src_ip", ""), GEOIP_DB_PATH) or "Unknown"
        for event in events
    )
    first_ts = escape_html(events[0].get("timestamp", "N/A"))
    last_ts = escape_html(events[-1].get("timestamp", "N/A"))

    lines = [
        f"📣 <b>Senitel Alert Batch</b> ({len(events)} alerts)",
        "━━━━━━━━━━━━━━━━━━━━",
        f"🕒 <b>Window:</b> {first_ts} → {last_ts}",
        f"🏴‍☠️ <b>Top attacker:</b> <code>{escape_html(sources.most_common(1)[0][0])}</code> ({sources.most_common(1)[0][1]})",
        f"🧩 <b>Top signature:</b> {escape_html(signatures.most_common(1)[0][0])} ({signatures.most_common(1)[0][1]})",
        f"🌍 <b>Top country:</b> {escape_html(countries.most_common(1)[0][0])} ({countries.most_common(1)[0][1]})",
    ]

    if blocked_ips:
        lines.append("")
        lines.append("⛔ <b>Blocked in this batch</b>")
        for ip in sorted(blocked_ips):
            lines.append(f"• <code>{escape_html(ip)}</code>")

    return "\n".join(lines)


def block_ip(ip: str, reason: str = "threshold") -> bool:
    if ip in get_local_ipv4_addresses_cached():
        log.warning("Attempted to block local host IP %s — skipped.", ip)
        return False
    if ip in WHITELIST_IPS:
        log.warning("Attempted to block whitelisted IP %s — skipped.", ip)
        return False

    blocked = load_blocked_ips()
    record = normalize_blocked_entry(blocked.get(ip))
    now = time.time()

    if record.get("expires_at") and float(record["expires_at"]) > now:
        record["expires_at"] = now + BAN_DURATION
        record["reason"] = reason
        blocked[ip] = record
        save_blocked_ips(blocked)
        log.info("Refreshed ban for IP: %s", ip)
        return True

    if not iptables_add_rule(ip):
        log.error("iptables block failed for %s", ip)
        return False

    blocked[ip] = {
        "banned_at": datetime.utcnow().isoformat() + "Z",
        "expires_at": now + BAN_DURATION,
        "reason": reason,
    }
    save_blocked_ips(blocked)
    log.info("Blocked IP: %s", ip)
    return True


def sweep_expired_bans() -> List[str]:
    now = time.time()
    expired: List[str] = []
    blocked = load_blocked_ips()
    changed = False

    for ip, raw_meta in list(blocked.items()):
        meta = normalize_blocked_entry(raw_meta)
        expires_at = meta.get("expires_at")
        if expires_at and float(expires_at) <= now:
            expired.append(ip)
            blocked.pop(ip, None)
            iptables_delete_rule(ip)
            changed = True

    if changed:
        save_blocked_ips(blocked)

    for ip in expired:
        try:
            run_command(["fail2ban-client", "set", "suricata", "unbanip", ip])
        except Exception:
            pass

    return expired


def parse_alert_line(line: str) -> Optional[Dict[str, Any]]:
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        return None
    if event.get("event_type") not in {"alert", "drop"}:
        return None

    alert = event.get("alert", {})
    signature = str(alert.get("signature", ""))
    src_ip = str(event.get("src_ip", "")).strip()
    dst_ip = str(event.get("dest_ip", "")).strip()
    proto = str(event.get("proto", "")).strip()

    # Drop decoder-noise alerts that do not provide actionable network context.
    if signature.startswith("SURICATA Ethertype unknown"):
        return None
    if not src_ip or src_ip in {"?", "unknown"}:
        return None
    if not dst_ip or dst_ip in {"?", "unknown"}:
        return None
    if not proto or proto in {"?", "unknown"}:
        return None

    # In portable IDS mode, monitor only inbound traffic to this host.
    local_ipv4s = get_local_ipv4_addresses_cached()
    if dst_ip not in local_ipv4s:
        return None
    if src_ip in local_ipv4s:
        return None
    
    # Skip alerts destined to Telegram API (prevents bot self-alerts)
    if dst_ip in TELEGRAM_API_IPS:
        return None
    
    if event.get("event_type") == "drop":
        return event
    severity = event.get("alert", {}).get("severity", 99)
    if severity not in ALERT_SEVERITY:
        return None
    return event


def read_event_stream() -> None:
    global last_ban_sweep

    log.info("Senitel Monitor started.")
    local_ipv4s = get_local_ipv4_addresses_cached()
    log.info("Monitoring inbound alerts for local IPs: %s", ", ".join(sorted(local_ipv4s)))
    send_telegram(
        "✅ <b>Senitel Monitor ONLINE</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Your system is now actively protected.\n"
        "Send /help to see available commands."
    )

    eve_path = Path(EVE_LOG)
    while not eve_path.exists():
        log.warning("Waiting for eve log: %s", EVE_LOG)
        time.sleep(5)

    with open(eve_path, "r", encoding="utf-8", errors="replace") as handle:
        file_size = handle.seek(0, 2)
        saved_offset = read_offset(MONITOR_OFFSET_FILE)
        if 0 < saved_offset <= file_size:
            handle.seek(saved_offset)
        else:
            handle.seek(file_size)

        batch: List[Dict[str, Any]] = []
        batch_started_at: Optional[float] = None
        blocked_in_batch: Set[str] = set()

        while True:
            line = handle.readline()
            now = time.time()

            if not line:
                if batch and batch_started_at is not None and now - batch_started_at >= ALERT_BATCH_WINDOW:
                    send_telegram(format_batch_summary(batch, blocked_in_batch), blocked_in_batch)
                    batch = []
                    batch_started_at = None
                    blocked_in_batch = set()

                if now - last_ban_sweep >= 30:
                    expired = sweep_expired_bans()
                    if expired:
                        send_telegram(
                            "⏳ <b>Senitel Ban Expiry</b>\n"
                            "━━━━━━━━━━━━━━━━━━━━\n"
                            + "\n".join(f"• <code>{escape_html(ip)}</code> ban expired" for ip in expired)
                        )
                    last_ban_sweep = now

                time.sleep(0.3)
                continue

            write_offset(MONITOR_OFFSET_FILE, handle.tell())
            event = parse_alert_line(line.strip())
            if not event:
                continue

            src_ip = str(event.get("src_ip", "unknown"))
            ip_alert_count[src_ip] += 1

            if batch and batch_started_at is not None and now - batch_started_at >= ALERT_BATCH_WINDOW:
                send_telegram(format_batch_summary(batch, blocked_in_batch), blocked_in_batch)
                batch = []
                batch_started_at = None
                blocked_in_batch = set()

            if batch_started_at is None:
                batch_started_at = now

            blocked = False
            if ip_alert_count[src_ip] >= BLOCK_THRESHOLD:
                blocked = block_ip(src_ip)
                if blocked:
                    blocked_in_batch.add(src_ip)
                    ip_alert_count[src_ip] = 0

            batch.append(event)
            log.info("[%s] %s — %s", "BLOCK" if blocked else "ALERT", src_ip, event.get("alert", {}).get("signature", "N/A"))

            if now - batch_started_at >= ALERT_BATCH_WINDOW:
                send_telegram(format_batch_summary(batch, blocked_in_batch), blocked_in_batch)
                batch = []
                batch_started_at = None
                blocked_in_batch = set()


if __name__ == "__main__":
    read_event_stream()
