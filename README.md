# Senitel - Intrusion Detection & Prevention System

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/downloads/)

**Senitel** is a comprehensive Intrusion Detection and Prevention System (IDS/IPS) that combines industry-standard security tools with remote command & control via Telegram. It integrates Suricata, fail2ban, iptables, and a Python-based Telegram bot to provide real-time threat detection and automated response capabilities.

## 🎯 Features

- **Real-time Threat Detection**: Powered by Suricata with custom and built-in IDS/IPS rules
- **Automated Response**: fail2ban integration with automatic IP blocking and ban expiry
- **Telegram Command Panel**: Remote monitoring and administration via Telegram bot
- **Alert Batching**: Intelligent alert aggregation to reduce noise
- **GeoIP Integration**: Identify attacker locations using MaxMind GeoIP2 database
- **Health Monitoring**: Self-test and health check capabilities
- **Persistent Configuration**: Runtime config stored in centralized `config.env`
- **Offset Tracking**: Resume from last log position after service restart
- **Service Management**: Systemd integration with auto-start capabilities

## 📋 System Requirements

### Hardware
- Ubuntu 20.04 LTS or later
- 4GB RAM minimum (8GB recommended for lab/production)
- 10GB disk space

### Software Dependencies
- Python 3.8+
- Suricata (latest)
- fail2ban
- iptables
- Telegram Bot Token (from @BotFather)

## 🚀 Quick Start

### 1. Prerequisites
```bash
# Clone the repository
git clone https://github.com/yourusername/senitel.git
cd senitel/senitel

# Install Python dependencies
pip install -r requirements.txt
```

### 2. Automated Setup
```bash
# Run the setup script (requires sudo for system-level configuration)
sudo bash setup.sh
```

The setup script will:
- Create `/opt/senitel` directory
- Copy configuration and Python modules
- Install Suricata and fail2ban
- Set up systemd services
- Initialize monitoring

### 3. Configuration
Edit the runtime configuration file:
```bash
sudo nano /opt/senitel/config.env
```

Key configuration variables:
- `BOT_TOKEN`: Your Telegram bot token
- `CHAT_ID`: Target Telegram chat ID
- `ALERT_SEVERITY`: Alert levels to monitor (e.g., "1,2,3")
- `BLOCK_THRESHOLD`: Number of alerts before blocking IP
- `ALERT_BATCH_WINDOW`: Time window for alert aggregation (seconds)
- `BAN_DURATION`: How long to block IPs (seconds)
- `GEOIP_DB_PATH`: Path to GeoIP2 database

### 4. Verify Installation
```bash
# Check service status
sudo systemctl is-active suricata fail2ban senitel-monitor senitel-bot

# Quick Telegram check
# Send /test command to your Senitel bot
```

## 📖 Usage

### Telegram Bot Commands

Open Telegram and chat with your Senitel bot:

| Command | Description |
|---------|-------------|
| `/help` | Display help message |
| `/status` | Show current system status |
| `/stats` | Display alert statistics |
| `/blocked` | List currently blocked IPs |
| `/recent` | Show recent security alerts |
| `/topattackers` | Identify top attack sources |
| `/banlist` | Display ban details with expiry |
| `/reload` | Reload Suricata rules |
| `/test` | Run self-test diagnostics |
| `/health` | Check service health status |
| `/unban <ip>` | Manually unban an IP address |

### Common Workflows

#### Check System Health
```bash
# In Telegram:
/test
/health
/status
```

#### Investigate Attack Activity
```bash
# In Telegram:
/recent        # Latest alerts
/topattackers  # Noisy sources
/stats         # Summary data
```

#### Manage Blocks
```bash
# In Telegram:
/blocked       # List blocked IPs
/unban 192.168.1.100  # Remove specific IP
/blocked       # Verify removal
```

## 📁 Project Structure

```
senitel/
├── senitel/                      # Main application directory
│   ├── bot.py                   # Telegram bot implementation
│   ├── monitor.py               # Alert monitoring and blocking logic
│   ├── senitel_common.py        # Shared utilities and config loader
│   ├── local.rules              # Custom Suricata detection rules
│   ├── requirements.txt          # Python dependencies
│   ├── setup.sh                 # Automated setup script
│   └── config/
│       ├── suricata-bot.service    # Bot systemd service
│       ├── suricata-monitor.service # Monitor systemd service
│       ├── suricata-filter.conf    # Suricata packet filter rules
│       └── suricata-jail.conf      # fail2ban jail configuration
├── docs/
│   ├── user-manual.md           # Operational manual
│   ├── victim-lab-setup.md      # Lab setup guide
│   ├── suricata-ips-telegram.md # Detailed architecture
│   └── main.tex                 # LaTeX documentation
└── LICENSE                      # MIT License
```

## 🔧 Configuration Management

### Runtime Configuration
All runtime settings are stored in `/opt/senitel/config.env`:

```bash
# Service Credentials
BOT_TOKEN=<your_token_here>
CHAT_ID=<your_chat_id_here>

# Alert Processing
ALERT_SEVERITY=1,2,3
ALERT_BATCH_WINDOW=10
BLOCK_THRESHOLD=5
BAN_DURATION=3600

# Health & Monitoring
HEALTH_CHECK_INTERVAL=60
GEOIP_DB_PATH=/opt/senitel/GeoLite2-City.mmdb
```

### Updating Configuration
After editing `config.env`:
```bash
sudo systemctl restart senitel-monitor senitel-bot
```

## 📊 Monitoring & Logs

### Service Status
```bash
# Check all services
sudo systemctl status suricata fail2ban senitel-monitor senitel-bot

# View specific service logs
sudo tail -f /opt/senitel/monitor.log
sudo tail -f /opt/senitel/bot.log
```

### Key Data Files
- `/opt/senitel/config.env` - Runtime configuration
- `/opt/senitel/blocked_ips.json` - Current blocked IPs
- `/opt/senitel/monitor.offset` - Eve log position
- `/var/log/suricata/eve.json` - Suricata event log
- `/var/lib/suricata/rules/local.rules` - Custom rules

## 🛡️ Security Considerations

- Keep `/opt/senitel/config.env` private (contains secrets)
- Don't share `BOT_TOKEN` in public repositories or screenshots
- Use environment variables for sensitive configuration
- Regularly update Ubuntu packages and Suricata rules
- Restrict SSH access to trusted hosts
- Review and test custom rules before deployment

## 🧪 Testing & Validation

### Self-Test
Run diagnostic checks:
```bash
# In Telegram:
/test
/health
```

### Safe Test Checklist
- [ ] `/test` returns service checks and rule count
- [ ] `/health` reports all services active
- [ ] `/recent` shows current events
- [ ] `/blocked` shows entries when threshold is hit
- [ ] `/unban <ip>` successfully removes IP
- [ ] `/reload` successfully reloads rules
- [ ] Service status commands report expected state

## 🔄 Lifecycle Management

### Start Services
```bash
sudo systemctl start suricata fail2ban senitel-monitor senitel-bot
```

### Stop Services
```bash
# Alerts only (traffic inspection continues)
sudo systemctl stop senitel-monitor senitel-bot

# Full IPS shutdown
sudo systemctl stop senitel-monitor senitel-bot fail2ban suricata
```

### View Service Logs
```bash
sudo journalctl -u senitel-monitor -f
sudo journalctl -u senitel-bot -f
```

## 🐛 Troubleshooting

### Bot Not Responding
1. Check service status: `sudo systemctl status senitel-bot`
2. Verify credentials in `config.env`
3. Check logs: `sudo tail -100 /opt/senitel/bot.log`
4. Restart: `sudo systemctl restart senitel-bot`

### No Alerts Received
1. Confirm Suricata is active: `sudo systemctl status suricata`
2. Check eve.json: `sudo tail -5 /var/log/suricata/eve.json`
3. Verify monitor: `sudo systemctl status senitel-monitor`
4. Check alert severity thresholds in `config.env`

### IPs Not Being Blocked
1. Verify threshold setting: `BLOCK_THRESHOLD`
2. Check fail2ban jail: `sudo fail2ban-client status suricata`
3. Review monitor logs for errors
4. Test with `/test` command

## 📚 Documentation

- **[User Manual](docs/user-manual.md)** - Day-to-day operation guide
- **[Victim Lab Setup](docs/victim-lab-setup.md)** - Build test environment
- **[Architecture Guide](docs/suricata-ips-telegram.md)** - Deep dive into design
- **[LaTeX Documentation](docs/main.tex)** - Formal documentation

## 🤝 Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see [LICENSE](LICENSE) file for details.

## 👥 Authors

- **Senitel Development Team**

## 🙏 Acknowledgments

- [Suricata](https://suricata.io/) - Network threat detection engine
- [fail2ban](https://www.fail2ban.org/) - Intrusion prevention software
- [python-telegram-bot](https://github.com/python-telegram-bot/python-telegram-bot) - Telegram Bot API wrapper
- [GeoIP2](https://www.maxmind.com/en/geoip2-databases) - Geographic IP information

## 📞 Support

For issues, questions, or feedback:
- Open an [Issue](https://github.com/yourusername/senitel/issues)
- Check [Existing Documentation](docs/)
- Review service logs in `/opt/senitel/`

---

**Status**: Active Development | **Last Updated**: April 2026 | **Python**: 3.8+
