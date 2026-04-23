#!/usr/bin/env python3
"""Senitel Telegram command bot."""

from __future__ import annotations

import json
import logging
import socket
import time
from collections import Counter, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

from senitel_common import (
    CONFIG,
    BOT_SERVICE,
    CHAT_ID,
    EVE_LOG,
    FAIL2BAN_SERVICE,
    MONITOR_SERVICE,
    SURICATA_RULES_FILE,
    SURICATA_SERVICE,
    escape_html,
    format_duration,
    load_json_file,
    lookup_country_label,
    run_command,
    save_json_file,
    service_status,
)

BOT_TOKEN = CONFIG["BOT_TOKEN"]
CHAT_ID = str(CONFIG["CHAT_ID"])
POLL_INTERVAL = 2
MAX_RECENT = 5
HEALTH_CHECK_INTERVAL = int(CONFIG["HEALTH_CHECK_INTERVAL"])
BOT_STARTED_AT = time.time()

TELEGRAM_ALERT_SIGNATURE_MARKERS = (
    "Observed Telegram API Domain",
    "SURICATA Ethertype unknown",
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.FileHandler(CONFIG["LOG_FILE"]), logging.StreamHandler()],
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

LAST_HEALTH_STATE: Dict[str, bool] = {
    SURICATA_SERVICE: True,
    FAIL2BAN_SERVICE: True,
    MONITOR_SERVICE: True,
    BOT_SERVICE: True,
}

HEALTH_WATCH_SERVICES = (SURICATA_SERVICE, MONITOR_SERVICE)


def telegram_api(method: str) -> str:
    return f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"


def send_message(
    text: str,
    chat_id: str = CHAT_ID,
    reply_markup: Optional[Dict[str, Any]] = None,
    reply_to_message_id: Optional[int] = None,
) -> None:
    if not BOT_TOKEN:
        log.error("BOT_TOKEN is missing")
        return
    payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    if reply_to_message_id is not None:
        payload["reply_parameters"] = {"message_id": reply_to_message_id}
    variants: List[Dict[str, Any]] = [payload]

    # Fallbacks for Telegram 400 errors in constrained chat contexts.
    no_reply = dict(payload)
    no_reply.pop("reply_parameters", None)
    variants.append(no_reply)

    no_markup = dict(no_reply)
    no_markup.pop("reply_markup", None)
    variants.append(no_markup)

    no_parse = dict(no_markup)
    no_parse.pop("parse_mode", None)
    variants.append(no_parse)

    last_error = ""
    for candidate in variants:
        try:
            response = requests.post(telegram_api("sendMessage"), json=candidate, timeout=8)
            if response.ok:
                return
            last_error = f"HTTP {response.status_code}: {response.text.strip()}"

            # Only retry alternate payload formats for Telegram 400 parse/reply errors.
            if response.status_code != 400:
                break
        except requests.RequestException as exc:
            # Network path issue: fail fast so command loop stays responsive.
            log.error("Send message network error: %s", exc)
            return

    log.error("Send message failed after retries: %s", last_error)


def get_updates(offset: Optional[int] = None) -> List[Dict[str, Any]]:
    params: Dict[str, Any] = {"timeout": 30}
    if offset is not None:
        params["offset"] = offset
    try:
        response = requests.get(telegram_api("getUpdates"), params=params, timeout=35)
        response.raise_for_status()
        return response.json().get("result", [])
    except Exception as exc:
        log.error("getUpdates failed: %s", exc)
        return []


def answer_callback(callback_query_id: str, text: str = "", show_alert: bool = False) -> None:
    try:
        requests.post(
            telegram_api("answerCallbackQuery"),
            json={"callback_query_id": callback_query_id, "text": text, "show_alert": show_alert},
            timeout=10,
        )
    except Exception:
        pass


def sync_telegram_commands() -> None:
    commands = [
        {"command": "help", "description": "Show command center"},
        {"command": "status", "description": "Service status"},
        {"command": "stats", "description": "Alert and block summary"},
        {"command": "blocked", "description": "Blocked and ban summary"},
        {"command": "recent", "description": "Latest alerts"},
        {"command": "topattackers", "description": "Top attacker IPs"},
        {"command": "reload", "description": "Reload Suricata rules"},
        {"command": "test", "description": "Run self-test"},
        {"command": "health", "description": "Health check"},
        {"command": "senitel_start", "description": "Start core services"},
        {"command": "senitel_stop", "description": "Stop core services"},
        {"command": "senitel_status", "description": "Core service status"},
        {"command": "senitel_restart", "description": "Restart core services"},
    ]

    try:
        requests.post(
            telegram_api("setMyCommands"),
            json={"commands": commands},
            timeout=10,
        )
    except Exception as exc:
        log.warning("Failed to sync Telegram commands: %s", exc)


def clear_legacy_reply_keyboard() -> None:
    try:
        requests.post(
            telegram_api("sendMessage"),
            json={
                "chat_id": CHAT_ID,
                "text": "🔄 Senitel UI refreshed.",
                "reply_markup": {"remove_keyboard": True},
            },
            timeout=10,
        )
    except Exception as exc:
        log.warning("Failed to clear legacy reply keyboard: %s", exc)


def load_blocked_ips() -> Dict[str, Any]:
    data = load_json_file(CONFIG["BLOCKED_IPS_FILE"], {})
    return data if isinstance(data, dict) else {}


def get_local_ipv4_addresses() -> set[str]:
    local_ips: set[str] = {"127.0.0.1"}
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


LOCAL_IPV4S = get_local_ipv4_addresses()


def parse_event_timestamp(event: Dict[str, Any]) -> Optional[float]:
    raw_ts = str(event.get("timestamp", "")).strip()
    if not raw_ts:
        return None
    try:
        # Handles Suricata timestamps like 2026-04-05T03:16:22.123456+0000 or Z suffix.
        normalized = raw_ts.replace("Z", "+00:00")
        if len(normalized) >= 5 and normalized[-5] in {"+", "-"} and normalized[-3] != ":":
            normalized = normalized[:-2] + ":" + normalized[-2:]
        return datetime.fromisoformat(normalized).timestamp()
    except ValueError:
        return None


def is_actionable_alert(event: Dict[str, Any]) -> bool:
    if event.get("event_type") != "alert":
        return False

    event_ts = parse_event_timestamp(event)
    if event_ts is None or event_ts < BOT_STARTED_AT:
        return False

    src_ip = str(event.get("src_ip", "")).strip()
    dst_ip = str(event.get("dest_ip", "")).strip()
    signature = str(event.get("alert", {}).get("signature", "")).strip()

    if not src_ip or not dst_ip or not signature:
        return False

    # Keep analytics aligned with monitor behavior: inbound-only and low-noise.
    if dst_ip not in LOCAL_IPV4S:
        return False
    if src_ip in LOCAL_IPV4S:
        return False
    if any(marker in signature for marker in TELEGRAM_ALERT_SIGNATURE_MARKERS):
        return False

    return True


def normalize_blocked_entry(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        return {"banned_at": value, "expires_at": None}
    return {"banned_at": None, "expires_at": None}


def blocked_sort_ts(meta: Dict[str, Any]) -> float:
    expires_at = meta.get("expires_at")
    if expires_at is not None:
        try:
            return float(expires_at)
        except (TypeError, ValueError):
            pass

    banned_at = meta.get("banned_at")
    if isinstance(banned_at, str) and banned_at:
        try:
            return datetime.fromisoformat(banned_at.replace("Z", "+00:00")).timestamp()
        except ValueError:
            pass
    return 0.0


def blocked_items() -> List[tuple[str, Dict[str, Any]]]:
    blocked = load_blocked_ips()
    items = [(ip, normalize_blocked_entry(meta)) for ip, meta in blocked.items()]
    items.sort(key=lambda item: blocked_sort_ts(item[1]), reverse=True)
    return items


def count_recent_alerts(limit_lines: int = 5000) -> List[Dict[str, Any]]:
    events: deque[Dict[str, Any]] = deque(maxlen=limit_lines)
    try:
        with open(EVE_LOG, "r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except Exception:
                    continue
                if is_actionable_alert(event):
                    events.append(event)
    except FileNotFoundError:
        return []
    return list(events)


def count_alerts_last_lines(limit_lines: int = 1000) -> int:
    try:
        with open(EVE_LOG, "r", encoding="utf-8", errors="replace") as handle:
            lines: deque[str] = deque(maxlen=limit_lines)
            for line in handle:
                lines.append(line)
    except FileNotFoundError:
        return 0

    alert_count = 0
    for line in lines:
        try:
            event = json.loads(line)
            if is_actionable_alert(event):
                alert_count += 1
        except Exception:
            continue
    return alert_count


def inline_main_menu() -> Dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                {"text": "System Status", "callback_data": "cmd:status"},
                {"text": "Health", "callback_data": "cmd:health"},
            ],
            [
                {"text": "Senitel Start", "callback_data": "cmd:senitel_start"},
                {"text": "Senitel Stop", "callback_data": "cmd:senitel_stop"},
            ],
            [
                {"text": "Senitel Service Status", "callback_data": "cmd:senitel_status"},
                {"text": "Senitel Restart", "callback_data": "cmd:senitel_restart"},
            ],
            [
                {"text": "Stats", "callback_data": "cmd:stats"},
                {"text": "Blocked", "callback_data": "cmd:blocked"},
            ],
            [
                {"text": "Recent Alerts", "callback_data": "cmd:recent"},
                {"text": "Top Attackers", "callback_data": "cmd:topattackers"},
            ],
            [
                {"text": "Reload Rules", "callback_data": "cmd:reload"},
                {"text": "Self Test", "callback_data": "cmd:test"},
            ],
        ]
    }


def inline_blocked_menu() -> Dict[str, Any]:
    blocked = blocked_items()
    keyboard: List[List[Dict[str, str]]] = []

    for ip, _meta in blocked[:8]:
        safe_ip = str(ip)
        keyboard.append(
            [
                {"text": f"Unban {safe_ip}", "callback_data": f"unban:{safe_ip}"},
                {"text": f"Copy {safe_ip}", "callback_data": f"showip:{safe_ip}"},
            ]
        )

    keyboard.append([
        {"text": "Refresh Blocked", "callback_data": "cmd:blocked"},
        {"text": "Main Menu", "callback_data": "cmd:help"},
    ])
    return {"inline_keyboard": keyboard}


def reply_markup_for_command(text: str) -> Dict[str, Any]:
    command = text.strip().split(maxsplit=1)[0].lower() if text.strip() else ""
    if command in {"/blocked", "/banlist", "/unban"}:
        return inline_blocked_menu()
    return inline_main_menu()


def format_service_line(name: str) -> str:
    status = service_status(name)
    return f"{'✅' if status.active else '❌'} <b>{escape_html(name)}</b>: {escape_html(status.state)}"


def cmd_help() -> str:
    return (
        "<b>Senitel - An Intrusion Detection and Prevention System</b>\n"
        "<b>Command Center</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "/status — Service status\n"
        "/stats — Alert and block summary\n"
        "/blocked — Blocked IPs + fail2ban summary\n"
        "/unban &lt;ip&gt; — Unban one IP\n"
        "/recent — Last 5 alerts\n"
        "/topattackers — Top 5 attacking IPs\n"
        "/banlist — Alias of /blocked\n"
        "/reload — Reload Suricata rules\n"
        "/test — Deep diagnostics (rules/files/services)\n"
        "/health — Quick runtime service health\n"
        "/senitel_start — Start core Senitel services\n"
        "/senitel_stop — Stop core Senitel services\n"
        "/senitel_status — Show core Senitel service status\n"
        "/senitel_restart — Restart core Senitel services\n"
        "\n"
        "The bot itself stays online while these control the core services.\n"
        "Stop/restart use a safe shutdown path so Suricata does not report a failed stop.\n"
        "Use inline buttons below for faster navigation."
    )


def format_command_output(output: str, max_len: int = 1200) -> str:
    output = output.strip()
    if not output:
        return "(no output)"
    if len(output) > max_len:
        return output[:max_len] + "\n... (truncated)"
    return output


def run_senitel_helper(helper_name: str, label: str) -> str:
    try:
        result = run_command([helper_name])
    except FileNotFoundError:
        return (
            f"❌ <b>{escape_html(helper_name)}</b> not found.\n"
            "Run setup again to install helper commands."
        )
    except Exception as exc:
        return f"❌ Failed to run <b>{escape_html(helper_name)}</b>: {escape_html(exc)}"

    raw_output = (result.stdout or "") + ("\n" + result.stderr if result.stderr else "")
    pretty = format_command_output(raw_output)

    if result.returncode == 0:
        return (
            f"✅ <b>{escape_html(label)} completed</b>\n"
            f"<pre>{escape_html(pretty)}</pre>"
        )

    return (
        f"❌ <b>{escape_html(label)} failed</b> (exit {result.returncode})\n"
        f"<pre>{escape_html(pretty)}</pre>"
    )


def core_service_names() -> List[str]:
    return [SURICATA_SERVICE, FAIL2BAN_SERVICE, MONITOR_SERVICE]


def core_service_state_lines() -> List[str]:
    return [format_service_line(name) for name in core_service_names()]


def run_core_systemctl(action: str, label: str) -> str:
    command = ["systemctl", action, *core_service_names()]
    result = run_command(command)

    # Suricata may land in failed after stop due to its control socket path.
    if action in {"stop", "restart"}:
        run_command(["systemctl", "reset-failed", SURICATA_SERVICE])

    lines = [f"🛠️ <b>{escape_html(label)}</b>", "━━━━━━━━━━━━━━━━━━━━"]
    lines.extend(core_service_state_lines())

    if result.returncode == 0:
        lines.append("✅ Completed.")
        return "\n".join(lines)

    output = format_command_output((result.stdout or "") + ("\n" + result.stderr if result.stderr else ""))
    lines.append(f"❌ Command failed (exit {result.returncode}).")
    lines.append(f"<pre>{escape_html(output)}</pre>")
    return "\n".join(lines)


def cmd_senitel_start() -> str:
    return run_core_systemctl("start", "Senitel Start")


def cmd_senitel_stop() -> str:
    return run_core_systemctl("stop", "Senitel Stop")


def cmd_senitel_status() -> str:
    lines = ["📋 <b>Senitel Core Service Status</b>", "━━━━━━━━━━━━━━━━━━━━"]
    lines.extend(core_service_state_lines())
    return "\n".join(lines)


def cmd_senitel_restart() -> str:
    return run_core_systemctl("restart", "Senitel Restart")


def cmd_status() -> str:
    recent_alerts = count_alerts_last_lines(1000)
    blocked_count = len(load_blocked_ips())
    lines = [
        "📊 <b>Senitel System Status</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        format_service_line(SURICATA_SERVICE),
        format_service_line(FAIL2BAN_SERVICE),
        format_service_line(MONITOR_SERVICE),
        format_service_line(BOT_SERVICE),
        "━━━━━━━━━━━━━━━━━━━━",
        f"🚨 <b>Recent Alerts:</b> {recent_alerts} (last 1000 events)",
        f"⛔ <b>Blocked IPs:</b> {blocked_count}",
        f"🕒 <b>Checked:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
    ]
    return "\n".join(lines)


def cmd_stats() -> str:
    alerts = count_recent_alerts(10000)
    blocked_count = len(load_blocked_ips())
    if not alerts:
        return (
            "📈 <b>Senitel Stats</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "✅ No alert data found yet.\n"
            f"⛔ <b>Blocked IPs:</b> {blocked_count}"
        )

    attacker_counter = Counter(event.get("src_ip", "unknown") for event in alerts)
    signature_counter = Counter(event.get("alert", {}).get("signature", "unknown") for event in alerts)
    top_attacker, top_count = attacker_counter.most_common(1)[0]
    top_signature, signature_count = signature_counter.most_common(1)[0]

    return (
        "📈 <b>Senitel Stats</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"🚨 <b>Alerts seen:</b> {len(alerts)}\n"
        f"⛔ <b>Blocked IPs:</b> {blocked_count}\n"
        f"🏴‍☠️ <b>Top attacker:</b> <code>{escape_html(top_attacker)}</code> ({top_count})\n"
        f"🧩 <b>Top signature:</b> {escape_html(top_signature)} ({signature_count})"
    )


def fail2ban_jail_ban_count(jail: str) -> int:
    result = run_command(["fail2ban-client", "status", jail])
    output = (result.stdout or result.stderr or "")
    if result.returncode != 0 or not output:
        return 0

    for raw in output.splitlines():
        line = raw.strip()
        if "Currently banned:" in line:
            value = line.split("Currently banned:", 1)[1].strip()
            try:
                return int(value)
            except ValueError:
                return 0
    return 0


def cmd_blocked() -> str:
    blocked = blocked_items()
    jails = list_fail2ban_jails()
    jail_counts: List[Tuple[str, int]] = [(jail, fail2ban_jail_ban_count(jail)) for jail in jails]
    total_fail2ban = sum(count for _, count in jail_counts)

    lines = ["⛔ <b>Blocked & Ban Summary</b>", "━━━━━━━━━━━━━━━━━━━━"]
    lines.append(f"🧱 <b>Local blocked list:</b> {len(blocked)}")
    lines.append(f"🔒 <b>fail2ban active bans:</b> {total_fail2ban} across {len(jails)} jail(s)")
    if jail_counts:
        jail_text = ", ".join(f"{escape_html(name)}={count}" for name, count in jail_counts)
        lines.append(f"📌 <b>Jails:</b> {jail_text}")

    if not blocked:
        lines.append("\n✅ No IPs are currently blocked in Senitel local list.")
        return "\n".join(lines)

    lines.append("")
    lines.append("<b>Top blocked IPs</b>")
    now = datetime.now().timestamp()
    for ip, meta in blocked[:20]:
        expires_at = meta.get("expires_at")
        if expires_at:
            try:
                remaining = int(float(expires_at) - now)
                expiry_text = f" — expires in {format_duration(remaining)}"
            except Exception:
                expiry_text = ""
        else:
            expiry_text = " — permanent"
        lines.append(f"🔴 <code>{escape_html(ip)}</code>{expiry_text}")
    if len(blocked) > 20:
        lines.append(f"... and {len(blocked) - 20} more.")
    lines.append("\nTap <b>Copy</b> from inline menu to quickly copy an IP.")
    lines.append("Use /unban &lt;ip&gt; or inline <b>Unban</b> buttons.")
    return "\n".join(lines)


def remove_all_iptables_drop_rules(ip: str) -> int:
    removed = 0
    while True:
        result = run_command(["iptables", "-D", "INPUT", "-s", ip, "-j", "DROP"])
        if result.returncode != 0:
            break
        removed += 1
    return removed


def list_fail2ban_jails() -> List[str]:
    result = run_command(["fail2ban-client", "status"])
    if result.returncode != 0:
        return ["suricata"]

    output = result.stdout or ""
    for line in output.splitlines():
        if "Jail list:" in line:
            jail_text = line.split("Jail list:", 1)[1].strip()
            jails = [item.strip() for item in jail_text.split(",") if item.strip()]
            return jails or ["suricata"]
    return ["suricata"]


def cmd_unban(ip: str) -> str:
    ip = ip.strip()
    if not ip:
        return "⚠️ Usage: /unban &lt;ip_address&gt;"

    blocked = load_blocked_ips()
    existed = ip in blocked
    removed_rules = remove_all_iptables_drop_rules(ip)
    if existed:
        blocked.pop(ip, None)
        save_json_file(CONFIG["BLOCKED_IPS_FILE"], blocked)

    jails = list_fail2ban_jails()
    jail_unban_hits = 0
    for jail in jails:
        try:
            result = run_command(["fail2ban-client", "set", jail, "unbanip", ip])
            if result.returncode == 0:
                jail_unban_hits += 1
        except Exception:
            continue

    if not existed and removed_rules == 0 and jail_unban_hits == 0:
        return f"⚠️ IP <code>{escape_html(ip)}</code> was not found in the block list or iptables."

    return (
        f"✅ IP <code>{escape_html(ip)}</code> has been unbanned.\n"
        f"• Local block list: {'removed' if existed else 'not present'}\n"
        f"• iptables DROP rules removed: {removed_rules}\n"
        f"• fail2ban jails checked: {len(jails)} (unban applied in {jail_unban_hits})"
    )


def cmd_recent() -> str:
    alerts = count_recent_alerts(5000)
    if not alerts:
        return "✅ No recent alerts found."

    recent = alerts[-MAX_RECENT:]
    lines = [f"🚨 <b>Last {len(recent)} Alerts</b>", "━━━━━━━━━━━━━━━━━━━━"]
    for event in reversed(recent):
        alert = event.get("alert", {})
        src_ip = event.get("src_ip", "?")
        country = lookup_country_label(src_ip, CONFIG["GEOIP_DB_PATH"])
        country_text = f" ({escape_html(country)})" if country else ""
        signature = escape_html(alert.get("signature", "N/A"))[:80]
        timestamp = str(event.get("timestamp", ""))[:19]
        lines.append(
            f"• <code>{escape_html(src_ip)}</code>{country_text} → {signature}\n"
            f"  🕒 {escape_html(timestamp)}"
        )
    return "\n\n".join(lines)


def cmd_top_attackers() -> str:
    alerts = count_recent_alerts(10000)
    if not alerts:
        return "✅ No attack data found."

    counter = Counter(event.get("src_ip", "unknown") for event in alerts)
    lines = ["🏴‍☠️ <b>Top 5 Attacking IPs</b>", "━━━━━━━━━━━━━━━━━━━━"]
    for index, (ip, count) in enumerate(counter.most_common(5), 1):
        country = lookup_country_label(ip, CONFIG["GEOIP_DB_PATH"])
        country_text = f" ({escape_html(country)})" if country else ""
        lines.append(f"{index}. <code>{escape_html(ip)}</code>{country_text} — {count} alerts")
    return "\n".join(lines)


def cmd_banlist() -> str:
    return cmd_blocked()


def cmd_reload() -> str:
    result = run_command(["suricatasc", "-c", "reload-rules"])
    if result.returncode == 0:
        return "✅ Senitel detection rules reloaded successfully."

    pid_candidates = [Path("/var/run/suricata.pid"), Path("/run/suricata.pid")]
    for pid_file in pid_candidates:
        if pid_file.exists():
            pid = pid_file.read_text(encoding="utf-8").strip()
            if pid:
                kill_result = run_command(["kill", "-USR2", pid])
                if kill_result.returncode == 0:
                    return "✅ Senitel rules reloaded via SIGUSR2."
    return "❌ Rule reload failed. Check Suricata service."


def cmd_test() -> str:
    rules_count = 0
    try:
        with open(SURICATA_RULES_FILE, "r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if "sid:900" in line:
                    rules_count += 1
    except FileNotFoundError:
        pass

    blocked_count = len(load_blocked_ips())
    statuses = [service_status(name) for name in (SURICATA_SERVICE, FAIL2BAN_SERVICE, MONITOR_SERVICE, BOT_SERVICE)]
    healthy = all(status.active for status in statuses)
    config_present = Path('/opt/senitel/config.env').exists()
    rules_present = Path(SURICATA_RULES_FILE).exists()
    result_lines = [
        "🧪 <b>Senitel Self-Test</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        "This is a deep diagnostic check (different from /health quick status).",
        *(f"{'✅' if status.active else '❌'} {escape_html(status.name)}: {escape_html(status.state)}" for status in statuses),
        f"📚 <b>Custom rules loaded:</b> {rules_count}",
        f"⛔ <b>Blocked IPs:</b> {blocked_count}",
        f"🔎 <b>Config file:</b> {'present' if config_present else 'missing'}",
        f"📄 <b>Rules file:</b> {'present' if rules_present else 'missing'}",
        f"🕒 <b>Result:</b> {'PASS' if healthy and rules_count > 0 and config_present and rules_present else 'CHECK'}",
    ]
    return "\n".join(result_lines)


def cmd_health() -> str:
    statuses = [service_status(name) for name in (SURICATA_SERVICE, FAIL2BAN_SERVICE, MONITOR_SERVICE, BOT_SERVICE)]
    bad = [status for status in statuses if not status.active]
    lines = ["💓 <b>Senitel Health</b>", "━━━━━━━━━━━━━━━━━━━━"]
    lines.append("Quick runtime health snapshot.")
    lines.extend(f"{'✅' if status.active else '❌'} {escape_html(status.name)}: {escape_html(status.state)}" for status in statuses)
    if bad:
        lines.append("⚠️ One or more services need attention.")
    else:
        lines.append("✅ All monitored services are running.")
    return "\n".join(lines)


def dispatch(text: str) -> str:
    text = text.strip()
    if text.startswith("/start") or text.startswith("/help"):
        return cmd_help()
    if text.startswith("/status"):
        return cmd_status()
    if text.startswith("/stats"):
        return cmd_stats()
    if text.startswith("/blocked"):
        return cmd_blocked()
    if text.startswith("/unban"):
        parts = text.split(maxsplit=1)
        return cmd_unban(parts[1] if len(parts) > 1 else "")
    if text.startswith("/recent"):
        return cmd_recent()
    if text.startswith("/topattackers"):
        return cmd_top_attackers()
    if text.startswith("/banlist"):
        return cmd_banlist()
    if text.startswith("/reload"):
        return cmd_reload()
    if text.startswith("/test"):
        return cmd_test()
    if text.startswith("/health"):
        return cmd_health()
    if text.startswith("/senitel_start"):
        return cmd_senitel_start()
    if text.startswith("/senitel_stop"):
        return cmd_senitel_stop()
    if text.startswith("/senitel_status"):
        return cmd_senitel_status()
    if text.startswith("/senitel_restart"):
        return cmd_senitel_restart()
    if text.startswith("/ips_status") or text.startswith("/ips_start") or text.startswith("/ips_stop"):
        return "ℹ️ IPS start/stop controls are disabled in portable IDS mode. Use systemctl on the VM when needed."
    return "❓ Unknown command. Send /help to see available commands."


def check_health_and_notify() -> None:
    for name in HEALTH_WATCH_SERVICES:
        status = service_status(name)
        previous = LAST_HEALTH_STATE.get(name, True)
        LAST_HEALTH_STATE[name] = status.active
        if previous and not status.active:
            send_message(
                f"🚨 <b>Health alert</b>\n━━━━━━━━━━━━━━━━━━━━\n<b>{escape_html(name)}</b> changed to <code>{escape_html(status.state)}</code>.\nUse /health or /status to inspect.",
                reply_markup=inline_main_menu(),
            )
        elif not previous and status.active:
            send_message(
                f"✅ <b>Health recovery</b>\n━━━━━━━━━━━━━━━━━━━━\n<b>{escape_html(name)}</b> is back online.",
                reply_markup=inline_main_menu(),
            )


def handle_update(update: Dict[str, Any]) -> None:
    callback = update.get("callback_query")
    if callback:
        message = callback.get("message", {})
        chat_id = str(message.get("chat", {}).get("id", ""))
        callback_id = callback.get("id", "")
        data = str(callback.get("data", ""))

        if chat_id != str(CHAT_ID):
            answer_callback(callback_id, "Unauthorized")
            return

        if data.startswith("unban:"):
            ip = data.split(":", 1)[1].strip()
            reply = cmd_unban(ip)
            markup = inline_blocked_menu()
        elif data.startswith("showip:"):
            ip = data.split(":", 1)[1].strip()
            answer_callback(callback_id, f"Copy IP: {ip}", show_alert=True)
            return
        elif data.startswith("cmd:"):
            legacy_cmd = "/" + data.split(":", 1)[1].strip()
            if legacy_cmd == "/top":
                legacy_cmd = "/topattackers"
            reply = dispatch(legacy_cmd)
            markup = reply_markup_for_command(legacy_cmd)
        else:
            reply = "❓ Unknown action."
            markup = inline_main_menu()

        answer_callback(callback_id, "Done")
        send_message(reply, chat_id=chat_id, reply_markup=markup, reply_to_message_id=message.get("message_id"))
        return

    msg = update.get("message", {})
    chat_id = str(msg.get("chat", {}).get("id", ""))
    text = msg.get("text", "")

    if chat_id != str(CHAT_ID):
        log.warning("Ignored message from unknown chat_id: %s", chat_id)
        return

    if text:
        log.info("Command received: %s", text)
        reply = dispatch(text)
        send_message(
            reply,
            chat_id=chat_id,
            reply_markup=reply_markup_for_command(text),
            reply_to_message_id=msg.get("message_id"),
        )


def run_bot() -> None:
    log.info("Senitel Command Bot started.")

    sync_telegram_commands()
    clear_legacy_reply_keyboard()

    send_message(
        "<b>Senitel - An Intrusion Detection and Prevention System</b>\n"
        "Bot online. Send /help to see available commands.",
        reply_markup=inline_main_menu(),
    )
    offset: Optional[int] = None
    last_health_check = 0.0

    while True:
        try:
            updates = get_updates(offset)
            for update in updates:
                offset = update["update_id"] + 1
                handle_update(update)

            now = time.time()
            if now - last_health_check >= HEALTH_CHECK_INTERVAL:
                check_health_and_notify()
                last_health_check = now

            time.sleep(POLL_INTERVAL)
        except KeyboardInterrupt:
            log.info("Senitel Bot stopped.")
            break
        except Exception as exc:
            log.error("Bot loop error: %s", exc)
            time.sleep(5)


if __name__ == "__main__":
    run_bot()
