# Senitel - An Intrusion Detection and Prevention System
# Updated Lab Setup Guide

This guide is for the updated Senitel build with:

- Shared runtime config via `/opt/senitel/config.env`
- Telegram inline admin buttons
- Alert batching
- Auto-expiry bans
- GeoIP labeling
- Health checks and self-test commands
- Monitor resume offset (no event loss during restart windows)

Use this guide for both a fresh deployment and upgrading an existing lab on another machine.

## 1. Requirements

- Ubuntu 22.04 or newer
- Root or sudo access
- Internet access from the VM/device
- Telegram bot token from BotFather
- Telegram chat ID
- Optional attacker/test host for generating traffic

Recommended VM/network:

- Bridged or routed networking (so Suricata sees real traffic)
- At least 2 CPU cores and 2 GB RAM

## 2. Copy the project

Move the full project folder to the target machine. Ensure it includes:

- `setup.sh`
- `bot.py`
- `monitor.py`
- `senitel_common.py`
- `local.rules`
- `config/suricata-bot.service`
- `config/suricata-monitor.service`
- `config/suricata-filter.conf`
- `config/suricata-jail.conf`
- `requirements.txt`

## 3. Fresh install (recommended)

From the project directory:

```bash
sudo bash setup.sh
```

When prompted, provide:

- Telegram bot token
- Telegram chat ID
- HOME_NET (example: `192.168.1.0/24`)
- Interface name (example: `ens33`)

The installer will:

1. Install dependencies (Suricata, fail2ban, Python packages)
2. Configure Suricata in IDS af-packet mode on your selected interface
3. Remove legacy NFQUEUE/override artifacts for portable deployments
4. Copy local rules to `/var/lib/suricata/rules/local.rules`
5. Deploy runtime files to `/opt/senitel`
6. Create shared config at `/opt/senitel/config.env`
7. Install and enable `senitel-monitor` and `senitel-bot`
8. Validate and start services in IDS-first mode
9. Install demo helpers: `senitel-start`, `senitel-stop`, `senitel-status`

## 4. Upgrade an existing deployment

If Senitel is already installed on the host, run:

```bash
sudo cp /opt/senitel/config.env /opt/senitel/config.env.bak
sudo bash setup.sh
sudo systemctl daemon-reload
sudo systemctl restart suricata fail2ban senitel-monitor senitel-bot
```

This preserves your token/chat settings while deploying updated runtime logic.

## 5. Verify services

```bash
sudo systemctl status suricata --no-pager
sudo systemctl status fail2ban --no-pager
sudo systemctl status senitel-monitor --no-pager
sudo systemctl status senitel-bot --no-pager
```

If any service is not active, inspect logs:

```bash
sudo journalctl -u suricata -n 100 --no-pager
sudo journalctl -u senitel-monitor -n 100 --no-pager
sudo journalctl -u senitel-bot -n 100 --no-pager
```

For demos, you can quickly toggle Senitel on/off:

```bash
senitel-start
senitel-stop
senitel-status
```

## 6. Verify Telegram features

In your Telegram chat with the bot:

1. Send `/help`
2. Send `/test`
3. Send `/health`
4. Send `/blocked`
5. Press inline buttons (`Status`, `Stats`, `Blocked`, `Reload`, `Health`)

Expected behavior:

- Bot responds with menu buttons
- Blocked list includes quick `Unban` buttons
- `/test` reports service state and custom rule count
- `/health` reports active/inactive monitored services

## 7. Important runtime files

- `/opt/senitel/config.env` - shared runtime configuration
- `/opt/senitel/senitel_common.py` - shared config/helpers
- `/opt/senitel/monitor.py` - monitor process
- `/opt/senitel/bot.py` - Telegram bot process
- `/opt/senitel/blocked_ips.json` - blocked entries and expiry metadata
- `/opt/senitel/monitor.offset` - last processed log byte offset
- `/var/log/suricata/eve.json` - Suricata alert stream
- `/var/lib/suricata/rules/local.rules` - custom rules

## 8. Config keys you will likely tune

Open:

```bash
sudo nano /opt/senitel/config.env
```

Common keys:

- `ALERT_BATCH_WINDOW` (seconds)
- `BAN_DURATION` (seconds)
- `BLOCK_THRESHOLD`
- `HEALTH_CHECK_INTERVAL` (seconds)
- `ALERT_SEVERITY` (example: `1,2`)
- `GEOIP_DB_PATH`
- `SURICATA_RULES_FILE`

After changes:

```bash
sudo systemctl restart senitel-monitor senitel-bot
```

## 9. GeoIP setup (optional but recommended)

If country labels do not appear in alerts, ensure a valid MMDB exists at `GEOIP_DB_PATH`.

Example path used by default:

- `/usr/share/GeoIP/GeoLite2-Country.mmdb`

If your DB is elsewhere, update `GEOIP_DB_PATH` in config and restart monitor.

## 10. Safe validation checklist

Run this flow after every install/upgrade:

1. `systemctl status` for all four services
2. `/test` returns pass/check details
3. Trigger test traffic and confirm batched alert messages
4. Confirm blocks appear in `/blocked`
5. Confirm auto-expiry unbans after `BAN_DURATION`
6. Confirm inline `Unban` button works

## 11. Troubleshooting quick map

- No Telegram messages:
	- Check `BOT_TOKEN` and `CHAT_ID` in config
	- Check bot logs: `journalctl -u senitel-bot -n 200 --no-pager`

- No monitor alerts:
	- Confirm `eve.json` is being written
	- Check monitor logs and `ALERT_SEVERITY`

- GeoIP missing in messages:
	- Verify `geoip2` installed and MMDB path exists

- Traffic lockout concern:
	- Confirm no stale NFQUEUE rules remain in iptables
	- Keep Senitel in IDS-first mode for portable lab demos

- Restarts skip old events unexpectedly:
	- Check `/opt/senitel/monitor.offset`
	- Ensure monitor has write permission under `/opt/senitel`

## 12. Rebuild same lab on another device

Repeat sections 2 through 6 on the new machine.

If you want identical behavior across machines, copy these files from the working lab before setup:

- `local.rules`
- `config/suricata-filter.conf`
- `config/suricata-jail.conf`
- Your preferred `config.env` values (never share bot token publicly)
