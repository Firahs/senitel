# Senitel - An Intrusion Detection and Prevention System
# User Manual

This manual explains how to operate Senitel after installation.

## 1. What Senitel Does

Senitel combines:

- Suricata (traffic inspection and detection)
- fail2ban and iptables (blocking)
- Telegram bot control panel (remote admin)

With the updated version, you get:

- Shared runtime config from `/opt/senitel/config.env`
- Inline bot buttons for fast admin actions
- Alert batching (noise reduction)
- Auto-expiry bans
- Health checks and self-test command
- Resume from last eve log offset after restart

## 2. Daily Startup Checks

Run these on the Ubuntu host:

```bash
sudo systemctl is-active suricata
sudo systemctl is-active fail2ban
sudo systemctl is-active senitel-monitor
sudo systemctl is-active senitel-bot
```

Expected output for each service:

```text
active
```

If any service is not active, see Troubleshooting section.

## 3. Telegram Bot Basics

Open Telegram chat with your Senitel bot and use:

- /help
- /status
- /stats
- /blocked
- /recent
- /topattackers
- /banlist
- /reload
- /test
- /health
- /unban <ip>

The bot also shows command menu buttons. Pressing a button sends the slash command as a normal chat message, and Senitel replies to that command message.

Command menu includes:

- /status
- /stats
- /blocked
- /recent
- /topattackers
- /banlist
- /reload
- /test
- /health

## 4. Typical Admin Workflow

## 4.1 Check Overall System

1. Send /test
2. Send /health
3. Send /status

Use these three commands at the beginning of each lab session.

## 4.2 Investigate Attack Activity

1. Send /recent to view latest alerts
2. Send /topattackers to identify noisy sources
3. Send /stats for current summary

## 4.3 Manage Blocks

1. Send /blocked to list blocked IPs and expiry state
2. Send /unban <ip> for manual removal
3. Verify by sending /blocked again

## 4.5 Service Control Policy

IPS lifecycle commands are disabled in bot chat for portability and stability.
Use VM service commands when needed:

1. `sudo systemctl restart suricata fail2ban senitel-monitor senitel-bot`
2. `sudo systemctl status suricata fail2ban senitel-monitor senitel-bot --no-pager`

## 4.4 Reload Rules

When you change local rules:

1. Update rules file
2. Send /reload
3. Send /test to confirm rule file is healthy

## 5. Alert Behavior

Senitel monitor reads `/var/log/suricata/eve.json`.

- High-severity alerts are grouped into batches
- Suricata drop events are also treated as actionable notifications
- Batch window is controlled by `ALERT_BATCH_WINDOW`
- If threshold is reached, attacker IP is blocked
- Block duration is controlled by `BAN_DURATION`
- Expired bans are automatically removed

If you are tuning severity, keep `ALERT_SEVERITY` broad enough to include the rules you care about. The default updated lab uses `1,2,3` so SSH brute-force and similar alerts are not filtered out.

## 6. Configuration You May Adjust

Edit runtime config:

```bash
sudo nano /opt/senitel/config.env
```

Common keys:

- ALERT_BATCH_WINDOW
- BLOCK_THRESHOLD
- BAN_DURATION
- HEALTH_CHECK_INTERVAL
- ALERT_SEVERITY
- GEOIP_DB_PATH

After any config change:

```bash
sudo systemctl restart senitel-monitor senitel-bot
```

## 7. Logs and Data Files

Main paths:

- `/opt/senitel/config.env`
- `/opt/senitel/blocked_ips.json`
- `/opt/senitel/monitor.offset`
- `/opt/senitel/monitor.log`
- `/opt/senitel/bot.log`
- `/var/log/suricata/eve.json`
- `/var/lib/suricata/rules/local.rules`

Quick log commands:

```bash
sudo tail -n 100 /opt/senitel/monitor.log
sudo tail -n 100 /opt/senitel/bot.log
sudo journalctl -u senitel-monitor -n 100 --no-pager
sudo journalctl -u senitel-bot -n 100 --no-pager
```

## 8. Troubleshooting

## 8.1 Bot does not reply

1. Check bot service status
2. Verify BOT_TOKEN and CHAT_ID in config
3. Check `/opt/senitel/bot.log`
4. Restart bot service

Commands:

```bash
sudo systemctl status senitel-bot --no-pager
sudo systemctl restart senitel-bot
```

## 8.2 No new alerts in Telegram

1. Confirm Suricata is active
2. Confirm eve.json is receiving events
3. Check monitor service logs
4. Validate ALERT_SEVERITY and thresholds

Commands:

```bash
sudo systemctl status suricata --no-pager
sudo tail -n 5 /var/log/suricata/eve.json
sudo systemctl status senitel-monitor --no-pager
```

## 8.3 IP stays blocked unexpectedly

1. Check `BAN_DURATION` value
2. Verify monitor is running ban expiry sweep
3. Manually unban with `/unban <ip>`

## 8.4 GeoIP country missing

1. Check GeoIP DB file exists
2. Verify `GEOIP_DB_PATH`
3. Restart monitor

## 9. Safe Test Checklist

Use this checklist after upgrades:

1. /test returns service checks and rule count
2. /health reports all services active
3. /recent shows current events
4. /blocked shows entries when threshold is hit
5. /unban <ip> works
6. /reload succeeds
7. Service status commands report expected state

## 10. Security Notes

- Keep `/opt/senitel/config.env` private
- Do not share BOT_TOKEN in screenshots or repos
- Restrict SSH access to trusted hosts
- Keep Ubuntu packages updated

## 11. Quick Recovery Commands

If you need a fast restart of all components:

```bash
sudo systemctl restart suricata fail2ban senitel-monitor senitel-bot
```

Then verify:

```bash
sudo systemctl is-active suricata fail2ban senitel-monitor senitel-bot
```

If all return active, Senitel is back online.

For demos, setup also installs direct helper commands:

```bash
senitel-start
senitel-stop
senitel-status
```

## 12. How to Stop or Start Services Safely

Use one of the modes below depending on what you need.

## 12.1 Stop Alerts but keep traffic flowing

This stops Telegram alerting and command handling only:

```bash
sudo systemctl stop senitel-monitor senitel-bot
```

Suricata remains active in IDS mode.

## 12.2 Stop core services safely

Then you can stop services safely:

```bash
sudo systemctl stop senitel-monitor senitel-bot suricata
```

## 12.3 Full IPS shutdown

If you want everything down:

```bash
sudo systemctl stop senitel-monitor senitel-bot fail2ban suricata
```

Optional, prevent auto-start on reboot:

```bash
sudo systemctl disable senitel-monitor senitel-bot fail2ban suricata
```

## 12.4 Start services again

Start core services:

```bash
sudo systemctl start suricata fail2ban senitel-monitor senitel-bot
```

Verify:

```bash
sudo systemctl is-active suricata fail2ban senitel-monitor senitel-bot
```
