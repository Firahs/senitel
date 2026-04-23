#!/bin/bash
# ============================================================
# Senitel - An Intrusion Detection and Prevention System
# Automated Setup with Telegram Integration
# Run: sudo bash setup.sh
# ============================================================

set -e

echo "============================================"
echo "  Senitel - An Intrusion Detection and Prevention System"
echo "               Automated Setup"
echo "============================================"
echo ""

# ---- Colors ----
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# ---- Check root ----
if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}ERROR: Please run as root (sudo bash setup.sh)${NC}"
    exit 1
fi

is_valid_bot_token() {
    [[ "$1" =~ ^[0-9]+:[A-Za-z0-9_-]{20,}$ ]]
}

is_valid_chat_id() {
    [[ "$1" =~ ^-?[0-9]+$ ]]
}

detect_default_iface() {
    local iface
    iface="$(ip -o -4 route show to default 2>/dev/null | awk '{print $5; exit}')"
    echo "${iface:-ens33}"
}

detect_default_home_net() {
    local iface="$1"
    local home_net
    home_net="$(ip -o -4 route show dev "$iface" proto kernel scope link 2>/dev/null | awk '{print $1; exit}')"
    if [ -z "$home_net" ]; then
        home_net="$(ip -o -4 route show 2>/dev/null | awk '$1 ~ /\/[0-9]+$/ {print $1; exit}')"
    fi
    echo "$home_net"
}

build_default_whitelist() {
    local iface="$1"
    local local_ip gateway

    local_ip="$(ip -o -4 addr show dev "$iface" 2>/dev/null | awk '{print $4}' | cut -d/ -f1 | head -1)"
    gateway="$(ip route show default 2>/dev/null | awk '{print $3; exit}')"

    printf '%s\n' "127.0.0.1" "$local_ip" "$gateway" \
        | awk 'NF { if (!seen[$0]++) out = out ? out","$0 : $0 } END { print out }'
}

prompt_with_default() {
    local __var_name="$1"
    local prompt_text="$2"
    local default_value="$3"
    local input_value

    read -r -p "$prompt_text [$default_value]: " input_value
    printf -v "$__var_name" '%s' "${input_value:-$default_value}"
}

should_edit_field() {
    local field_id="$1"
    [[ ",$EDIT_FIELDS," == *",${field_id},"* ]]
}

# ---- Configuration ----
CONFIG_FILE="/opt/senitel/config.env"
IFACE_DEFAULT="$(detect_default_iface)"
HOME_NET_DEFAULT="$(detect_default_home_net "$IFACE_DEFAULT")"
HOME_NET_DEFAULT="${HOME_NET_DEFAULT:-192.168.1.0/24}"
WHITELIST_DEFAULT="$(build_default_whitelist "$IFACE_DEFAULT")"
WHITELIST_DEFAULT="${WHITELIST_DEFAULT:-127.0.0.1}"

USE_SAVED_BASELINE="false"

if [ -f "$CONFIG_FILE" ]; then
    source "$CONFIG_FILE"
    echo -e "${GREEN}Found saved configuration:${NC}"
    echo "  Bot Token:  ${BOT_TOKEN:0:10}...${BOT_TOKEN: -5}"
    echo "  Chat ID:    $CHAT_ID"
    echo "  HOME_NET:   $HOME_NET"
    echo "  Interface:  $IFACE"
    echo "  Whitelist:  ${WHITELIST_IPS:-<empty>}"
    echo ""

    if ! is_valid_bot_token "$BOT_TOKEN"; then
        echo -e "${YELLOW}Saved BOT_TOKEN format looks invalid.${NC}"
    fi
    if ! is_valid_chat_id "$CHAT_ID"; then
        echo -e "${YELLOW}Saved CHAT_ID format looks invalid.${NC}"
    fi

    read -r -p "Use saved config as baseline? (Y/n): " USE_SAVED
    if [[ ! "$USE_SAVED" =~ ^[Nn]$ ]]; then
        USE_SAVED_BASELINE="true"
    fi
fi

BOT_TOKEN_VALUE=""
CHAT_ID_VALUE=""
HOME_NET_VALUE="$HOME_NET_DEFAULT"
IFACE_VALUE="$IFACE_DEFAULT"
WHITELIST_VALUE="$WHITELIST_DEFAULT"

if [ "$USE_SAVED_BASELINE" = "true" ]; then
    BOT_TOKEN_VALUE="${BOT_TOKEN:-}"
    CHAT_ID_VALUE="${CHAT_ID:-}"
    HOME_NET_VALUE="${HOME_NET:-$HOME_NET_DEFAULT}"
    IFACE_VALUE="${IFACE:-$IFACE_DEFAULT}"
    WHITELIST_VALUE="${WHITELIST_IPS:-$WHITELIST_DEFAULT}"

    read -r -p "Edit specific settings? (y/N): " EDIT_SPECIFIC
    if [[ "$EDIT_SPECIFIC" =~ ^[Yy]$ ]]; then
        echo "Select fields to edit (comma-separated):"
        echo "  1) Bot Token"
        echo "  2) Chat ID"
        echo "  3) HOME_NET"
        echo "  4) Interface"
        echo "  5) Whitelisted IPs"
        read -r -p "Enter field numbers (e.g., 2,5): " EDIT_FIELDS
        EDIT_FIELDS="$(echo "$EDIT_FIELDS" | tr -d '[:space:]')"
    else
        EDIT_FIELDS=""
    fi
else
    EDIT_FIELDS="1,2,3,4,5"
fi

if should_edit_field 1; then
    if [ -n "$BOT_TOKEN_VALUE" ]; then
        read -r -p "Enter Telegram Bot Token (Enter to keep current): " BOT_TOKEN_INPUT
        BOT_TOKEN_VALUE="${BOT_TOKEN_INPUT:-$BOT_TOKEN_VALUE}"
    else
        read -r -p "Enter your Telegram Bot Token: " BOT_TOKEN_VALUE
    fi
fi

if should_edit_field 2; then
    if [ -n "$CHAT_ID_VALUE" ]; then
        prompt_with_default CHAT_ID_VALUE "Enter your Telegram Chat ID" "$CHAT_ID_VALUE"
    else
        read -r -p "Enter your Telegram Chat ID: " CHAT_ID_VALUE
    fi
fi

if should_edit_field 3; then
    prompt_with_default HOME_NET_VALUE "Enter your HOME_NET subnet (e.g., 192.168.1.0/24)" "$HOME_NET_VALUE"
fi

if should_edit_field 4; then
    prompt_with_default IFACE_VALUE "Enter your network interface name" "$IFACE_VALUE"
fi

if should_edit_field 5; then
    read -r -p "Enter whitelisted IPs (comma-separated, 'none' for empty) [$WHITELIST_VALUE]: " WHITELIST_INPUT
    WHITELIST_VALUE="${WHITELIST_INPUT:-$WHITELIST_VALUE}"
fi

if [ -z "$BOT_TOKEN_VALUE" ] || [ -z "$CHAT_ID_VALUE" ] || [ -z "$HOME_NET_VALUE" ] || [ -z "$IFACE_VALUE" ]; then
    echo -e "${RED}ERROR: Bot token, chat ID, HOME_NET, and interface are required.${NC}"
    exit 1
fi

if ! is_valid_bot_token "$BOT_TOKEN_VALUE"; then
    echo -e "${RED}ERROR: BOT_TOKEN format is invalid. Expected: <digits>:<token>${NC}"
    exit 1
fi

if ! is_valid_chat_id "$CHAT_ID_VALUE"; then
    echo -e "${RED}ERROR: CHAT_ID must be numeric (example: 123456789 or -1001234567890).${NC}"
    exit 1
fi

if [[ "${WHITELIST_VALUE,,}" == "none" ]]; then
    WHITELIST_VALUE=""
fi

# Normalize comma-separated whitelist values.
WHITELIST_VALUE="$(echo "$WHITELIST_VALUE" | sed -E 's/[[:space:]]*,[[:space:]]*/,/g; s/^[[:space:]]+//; s/[[:space:]]+$//; s/^,+//; s/,+$//')"

BOT_TOKEN="$BOT_TOKEN_VALUE"
CHAT_ID="$CHAT_ID_VALUE"
HOME_NET="$HOME_NET_VALUE"
IFACE="$IFACE_VALUE"
WHITELIST_IPS="$WHITELIST_VALUE"

# Save config for future runs
mkdir -p /opt/senitel
cat > "$CONFIG_FILE" << CONF
BOT_TOKEN="$BOT_TOKEN"
CHAT_ID="$CHAT_ID"
HOME_NET="$HOME_NET"
IFACE="$IFACE"
EVE_LOG="/var/log/suricata/eve.json"
BLOCKED_IPS_FILE="/opt/senitel/blocked_ips.json"
LOG_FILE="/opt/senitel/bot.log"
MONITOR_LOG_FILE="/opt/senitel/monitor.log"
MONITOR_OFFSET_FILE="/opt/senitel/monitor.offset"
SURICATA_RULES_FILE="/var/lib/suricata/rules/local.rules"
SURICATA_SERVICE="suricata"
MONITOR_SERVICE="senitel-monitor"
BOT_SERVICE="senitel-bot"
FAIL2BAN_SERVICE="fail2ban"
ALERT_BATCH_WINDOW="5"
BLOCK_THRESHOLD="5"
BAN_DURATION="$((24 * 60 * 60))"
HEALTH_CHECK_INTERVAL="60"
ALERT_SEVERITY="1,2,3"
GEOIP_DB_PATH="/usr/share/GeoIP/GeoLite2-Country.mmdb"
WHITELIST_IPS="$WHITELIST_IPS"
LOCAL_IP_REFRESH_INTERVAL="60"
CONF
chmod 600 "$CONFIG_FILE"
echo -e "${GREEN}Configuration saved to $CONFIG_FILE${NC}"

read -p "Send Telegram startup test message after setup? (Y/n): " SEND_STARTUP_TEST

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# ============================================================
# STEP 1: System Update & Dependencies
# ============================================================
echo -e "\n${GREEN}[1/9] Installing system dependencies...${NC}"
apt update && apt upgrade -y
apt install -y python3 python3-pip iptables curl wget git software-properties-common
pip3 install -r "${SCRIPT_DIR}/requirements.txt"

# ============================================================
# STEP 2: Install Suricata
# ============================================================
echo -e "\n${GREEN}[2/9] Installing Suricata IPS engine...${NC}"
add-apt-repository ppa:oisf/suricata-stable -y
apt update
apt install -y suricata

echo "Suricata version: $(suricata -V 2>&1 | head -1)"

# ============================================================
# STEP 3: Configure Suricata for IDS mode
# ============================================================
echo -e "\n${GREEN}[3/9] Configuring Suricata for Senitel...${NC}"

# Backup original config
cp /etc/suricata/suricata.yaml /etc/suricata/suricata.yaml.bak

# Update HOME_NET
sed -i "s|HOME_NET:.*|HOME_NET: \"[${HOME_NET}]\"|" /etc/suricata/suricata.yaml

# Apply selected network interface to af-packet capture blocks.
python3 - <<PY
import re
from pathlib import Path

iface = ${IFACE@Q}
path = Path('/etc/suricata/suricata.yaml')
lines = path.read_text().splitlines()

in_af_packet = False
updated = 0
new_lines = []

for line in lines:
    stripped = line.strip()

    if stripped.startswith('af-packet:'):
        in_af_packet = True
        new_lines.append(line)
        continue

    # Exit af-packet block on next top-level key.
    if in_af_packet and line and not line.startswith(' ') and not line.startswith('\t') and not stripped.startswith('#'):
        in_af_packet = False

    if in_af_packet and re.match(r'^\s*-\s*interface\s*:\s*', line):
        indent = line.split('-', 1)[0]
        new_lines.append(f"{indent}- interface: {iface}")
        updated += 1
    else:
        new_lines.append(line)

path.write_text('\n'.join(new_lines) + '\n')
print(f"Updated af-packet interface entries: {updated}")
PY
echo -e "${GREEN}Suricata capture interface set to ${IFACE}${NC}"

# Ensure we stay on default Suricata service mode for portability.
rm -f /etc/systemd/system/suricata.service.d/override.conf
systemctl daemon-reload
echo -e "${GREEN}Suricata set to portable IDS mode (af-packet)${NC}"

# Copy custom local rules to where Suricata actually loads them
# default-rule-path is /var/lib/suricata/rules (NOT /etc/suricata/rules)
mkdir -p /var/lib/suricata/rules
cp "${SCRIPT_DIR}/local.rules" /var/lib/suricata/rules/local.rules

# Add local.rules to suricata.yaml rule-files if not already present
if ! grep -q "local.rules" /etc/suricata/suricata.yaml; then
    sed -i '/^rule-files:/,/^$/{/suricata.rules/a\  - local.rules
}' /etc/suricata/suricata.yaml
fi
echo -e "${GREEN}Senitel custom rules installed and registered${NC}"

# Update and download ET Open rules
suricata-update
suricata-update enable-source et/open || echo -e "${YELLOW}ET Open may already be enabled${NC}"
suricata-update

# ============================================================
# STEP 4: Install fail2ban & iptables-persistent
# ============================================================
echo -e "\n${GREEN}[4/9] Installing fail2ban & iptables-persistent...${NC}"
apt install -y fail2ban iptables-persistent

cp "${SCRIPT_DIR}/config/suricata-filter.conf" /etc/fail2ban/filter.d/suricata.conf
cp "${SCRIPT_DIR}/config/suricata-jail.conf"   /etc/fail2ban/jail.d/suricata.conf

systemctl restart fail2ban
systemctl enable fail2ban
echo "fail2ban configured with Senitel jail."

# ============================================================
# STEP 5: Deploy Senitel Scripts
# ============================================================
echo -e "\n${GREEN}[5/9] Deploying Senitel to /opt/senitel/...${NC}"
mkdir -p /opt/senitel

# Copy and configure monitor.py
cp "${SCRIPT_DIR}/monitor.py" /opt/senitel/monitor.py
chmod +x /opt/senitel/monitor.py

# Copy and configure bot.py
cp "${SCRIPT_DIR}/bot.py" /opt/senitel/bot.py
chmod +x /opt/senitel/bot.py

# Copy shared helper module
cp "${SCRIPT_DIR}/senitel_common.py" /opt/senitel/senitel_common.py
chmod +x /opt/senitel/senitel_common.py

# Initialize blocked IPs store
echo "{}" > /opt/senitel/blocked_ips.json
echo "0" > /opt/senitel/monitor.offset

# Reset historical alert/log data so each setup starts fresh.
EVE_LOG_PATH="${EVE_LOG:-/var/log/suricata/eve.json}"
mkdir -p "$(dirname "$EVE_LOG_PATH")"
touch "$EVE_LOG_PATH"
: > "$EVE_LOG_PATH"
: > /opt/senitel/monitor.log
: > /opt/senitel/bot.log

echo "Senitel scripts deployed and configured."

# ============================================================
# STEP 6: Install Systemd Services
# ============================================================
echo -e "\n${GREEN}[6/9] Installing Senitel systemd services...${NC}"
cp "${SCRIPT_DIR}/config/suricata-monitor.service" /etc/systemd/system/senitel-monitor.service
cp "${SCRIPT_DIR}/config/suricata-bot.service"     /etc/systemd/system/senitel-bot.service

systemctl daemon-reload

# ============================================================
# STEP 7: Start Suricata & Senitel services
# ============================================================
echo -e "\n${GREEN}[7/9] Starting Suricata and Senitel services (phased)...${NC}"

systemctl enable suricata
systemctl restart suricata

# Wait for Suricata to fully load rules and start the engine
# Suricata needs 30-60s to load 65k+ rules before alerts stabilize
echo "  ⏳ Waiting for Suricata engine to fully initialize (this takes 30-60s)..."
TIMEOUT=120
ELAPSED=0
ACTIVE_STREAK=0
while [ $ELAPSED -lt $TIMEOUT ]; do
    if journalctl -u suricata -n 80 --no-pager 2>/dev/null | grep -qi "engine started"; then
        echo "  ✅ Suricata engine fully started"
        break
    fi

    if systemctl is-active --quiet suricata; then
        ACTIVE_STREAK=$((ACTIVE_STREAK + 1))
        if [ $ACTIVE_STREAK -ge 2 ]; then
            echo "  ✅ Suricata service is active; continuing setup."
            break
        fi
    else
        ACTIVE_STREAK=0
    fi

    sleep 5
    ELAPSED=$((ELAPSED + 5))
    echo "  ⏳ Still waiting... (${ELAPSED}s)"
done

if [ $ELAPSED -ge $TIMEOUT ]; then
    echo -e "${YELLOW}  ⚠️  Suricata readiness signal not observed in time. Proceeding with service-active checks.${NC}"
fi

echo "  ▶ Starting Senitel services..."
systemctl enable senitel-monitor
systemctl start senitel-monitor
echo "  ✅ Senitel Monitor started"

systemctl enable senitel-bot
systemctl start senitel-bot
echo "  ✅ Senitel Bot started"

# ============================================================
# STEP 8: Clean legacy firewall artifacts
# ============================================================
echo -e "\n${GREEN}[8/9] Cleaning legacy firewall artifacts...${NC}"

while iptables -D INPUT -j NFQUEUE --queue-num 0 2>/dev/null; do :; done
while iptables -D FORWARD -j NFQUEUE --queue-num 0 2>/dev/null; do :; done
while iptables -D OUTPUT -j NFQUEUE --queue-num 0 2>/dev/null; do :; done

while iptables -t mangle -D INPUT -j NFQUEUE --queue-num 0 2>/dev/null; do :; done
while iptables -t mangle -D FORWARD -j NFQUEUE --queue-num 0 2>/dev/null; do :; done
while iptables -t mangle -D OUTPUT -j NFQUEUE --queue-num 0 2>/dev/null; do :; done

for tg_ip in 149.154.166.110 149.154.167.110 149.154.168.110 149.154.169.110; do
    while iptables -D INPUT -s "$tg_ip" -p tcp --sport 443 -j ACCEPT 2>/dev/null; do :; done
done

netfilter-persistent save
echo "Legacy firewall artifacts removed; setup is clean and ready."

# ============================================================
# STEP 9: Install Senitel commands
# ============================================================
echo -e "\n${GREEN}[9/9] Installing Senitel commands...${NC}"

cat > /usr/local/bin/senitel-start << 'EOF'
#!/bin/bash
sudo systemctl start suricata fail2ban senitel-monitor senitel-bot
sudo systemctl is-active suricata fail2ban senitel-monitor senitel-bot
EOF
chmod +x /usr/local/bin/senitel-start

cat > /usr/local/bin/senitel-stop << 'EOF'
#!/bin/bash
print_status() {
    for unit in suricata fail2ban senitel-monitor senitel-bot; do
        if systemctl is-active --quiet "$unit"; then
            echo active
        else
            echo inactive
        fi
    done
}

sudo systemctl stop senitel-monitor senitel-bot fail2ban
sudo systemctl stop suricata || true
for _ in 1 2 3 4 5; do
    systemctl is-active --quiet suricata || break
    sleep 1
done
sudo systemctl reset-failed suricata
print_status
EOF
chmod +x /usr/local/bin/senitel-stop

cat > /usr/local/bin/senitel-status << 'EOF'
#!/bin/bash
sudo systemctl status suricata fail2ban senitel-monitor senitel-bot --no-pager
EOF
chmod +x /usr/local/bin/senitel-status

cat > /usr/local/bin/senitel-restart << 'EOF'
#!/bin/bash
print_status() {
    for unit in suricata fail2ban senitel-monitor senitel-bot; do
        if systemctl is-active --quiet "$unit"; then
            echo active
        else
            echo inactive
        fi
    done
}

sudo systemctl stop senitel-monitor fail2ban
sudo systemctl stop suricata || true
for _ in 1 2 3 4 5; do
    systemctl is-active --quiet suricata || break
    sleep 1
done
sudo systemctl reset-failed suricata

sudo systemctl start suricata fail2ban senitel-monitor senitel-bot
print_status
EOF
chmod +x /usr/local/bin/senitel-restart

cat > /usr/local/bin/senitel-watch << 'EOF'
#!/bin/bash
EVE_LOG=""

if ! command -v sudo >/dev/null 2>&1; then
    echo "sudo is required for senitel-watch"
    exit 1
fi

if [ -f "/opt/senitel/config.env" ]; then
    # Read EVE_LOG safely from config.env if available.
    EVE_LOG="$(sudo sh -c "grep -E '^EVE_LOG=' /opt/senitel/config.env 2>/dev/null | head -1 | cut -d'=' -f2- | sed -e 's/^\"//' -e 's/\"$//'" )"
fi

if [ -z "$EVE_LOG" ] || ! sudo test -f "$EVE_LOG"; then
    for candidate in \
        "/var/log/suricata/eve.json" \
        "/var/log/suricata/eve-alert.json" \
        "/var/log/suricata/eve.ndjson"
    do
        if sudo test -f "$candidate"; then
            EVE_LOG="$candidate"
            break
        fi
    done
fi

if [ -z "$EVE_LOG" ] || ! sudo test -f "$EVE_LOG"; then
    echo "No Suricata eve log file found."
    echo "Checked config EVE_LOG and common paths under /var/log/suricata/."
    echo "Run: senitel-status"
    exit 1
fi

echo "Watching realtime Suricata alerts from $EVE_LOG (Ctrl+C to stop)..."

sudo python3 - "$EVE_LOG" << 'PY'
import json
import sys
import time

eve_path = sys.argv[1]

with open(eve_path, "r", encoding="utf-8", errors="replace") as handle:
    handle.seek(0, 2)
    while True:
        line = handle.readline()
        if not line:
            time.sleep(0.2)
            continue

        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue

        if event.get("event_type") not in {"alert", "drop"}:
            continue

        alert = event.get("alert", {})
        ts = event.get("timestamp", "?")
        src = event.get("src_ip", "?")
        dst = event.get("dest_ip", "?")
        proto = event.get("proto", "?")
        sev = alert.get("severity", "?")
        sig = alert.get("signature", "N/A")
        etype = str(event.get("event_type", "alert")).upper()

        print(f"[{ts}] {etype} sev={sev} {src} -> {dst} {proto} | {sig}", flush=True)
PY
EOF
chmod +x /usr/local/bin/senitel-watch

cat > /usr/local/bin/senitel-help << 'EOF'
#!/bin/bash
echo "Senitel - An Intrusion Detection and Prevention System"
echo ""
echo "Host commands:"
echo "  senitel-start      Start all Senitel services"
echo "  senitel-stop       Stop all Senitel services"
echo "  senitel-status     Show service status"
echo "  senitel-restart    Restart all Senitel services"
echo "  senitel-watch      Watch realtime attack alerts"
echo "  senitel-help       Show this help"
echo ""
echo "Telegram commands:"
echo "  /help"
echo "  /status   /stats   /blocked"
echo "  /recent   /topattackers"
echo "  /senitel_start   /senitel_stop"
echo "  /senitel_status  /senitel_restart"
echo ""
echo "Note: Telegram Senitel control commands manage core services only; bot stays online."
EOF
chmod +x /usr/local/bin/senitel-help

# Clean up legacy demo wrappers and old alias profile from older setup versions.
rm -f /usr/local/bin/start /usr/local/bin/stop /usr/local/bin/senitel-control /etc/profile.d/senitel-aliases.sh

# Final fresh-start reset: clear runtime history after all setup activity.
echo -e "\n${GREEN}[Final] Resetting runtime history for a fresh baseline...${NC}"
systemctl stop senitel-monitor senitel-bot || true
mkdir -p "$(dirname "$EVE_LOG_PATH")"
touch "$EVE_LOG_PATH"
: > "$EVE_LOG_PATH"
echo "{}" > /opt/senitel/blocked_ips.json
echo "0" > /opt/senitel/monitor.offset
: > /opt/senitel/monitor.log
: > /opt/senitel/bot.log
systemctl start senitel-monitor senitel-bot
echo "Runtime alert history cleared and monitor/bot restarted on a clean baseline."

if [[ ! "$SEND_STARTUP_TEST" =~ ^[Nn]$ ]]; then
    TEST_TEXT="✅ Senitel setup complete on $(hostname). Services are active."
    TELEGRAM_TEST_RESPONSE=$(curl -sS --max-time 15 -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
      -d "chat_id=${CHAT_ID}" \
      --data-urlencode "text=${TEST_TEXT}" || true)

    if echo "$TELEGRAM_TEST_RESPONSE" | grep -q '"ok":true'; then
        echo -e "${GREEN}Telegram startup test message sent successfully.${NC}"
    else
        echo -e "${YELLOW}Telegram startup test message failed. Check BOT_TOKEN/CHAT_ID/network.${NC}"
    fi
fi

# ============================================================
# DONE
# ============================================================
echo ""
echo "============================================"
echo -e "${GREEN}  ✅ SENITEL SETUP COMPLETE!${NC}"
echo "============================================"
echo ""
echo "Services running:"
echo "  • Suricata Engine     → systemctl status suricata"
echo "  • Senitel Monitor     → systemctl status senitel-monitor"
echo "  • Senitel Bot         → systemctl status senitel-bot"
echo "  • fail2ban            → systemctl status fail2ban"
echo ""
echo "Basic Senitel commands (host):"
echo "  • Start Senitel       → senitel-start"
echo "  • Stop Senitel        → senitel-stop"
echo "  • Senitel status      → senitel-status"
echo "  • Restart all         → senitel-restart"
echo "  • Realtime watch      → senitel-watch"
echo "  • Usage help          → senitel-help"
echo "  • Restart core        → systemctl restart suricata fail2ban senitel-monitor"
echo "    (host helper commands include senitel-bot service)"
echo ""
echo "Basic Senitel commands (Telegram):"
echo "  • /help"
echo "  • /status  /stats  /blocked"
echo "  • /recent  /topattackers"
echo "  • /senitel_start  /senitel_stop  /senitel_status"
echo "  • /senitel_restart (core services only, bot stays online)"
echo ""
echo "Logs:"
echo "  • Suricata events     → /var/log/suricata/eve.json"
echo "  • Senitel Monitor log → /opt/senitel/monitor.log"
echo "  • Senitel Bot log     → /opt/senitel/bot.log"
echo "  • Setup resets alert/log history for a fresh start"
echo ""
echo "Test your Senitel bot by sending /help on Telegram!"
echo ""
CUSTOM_RULE_COUNT=$(grep -c 'sid:' "${SCRIPT_DIR}/local.rules" 2>/dev/null || true)
echo -e "${GREEN}Custom rules loaded:${NC} ${CUSTOM_RULE_COUNT:-0}"
echo ""
