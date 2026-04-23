# Contributing to Senitel

Thank you for your interest in contributing to Senitel! This document provides guidelines and instructions for contributing.

## Code of Conduct

- Be respectful and constructive
- Focus on the code, not the person
- Help others learn and grow
- Report security issues privately

## Getting Started

### 1. Fork and Clone
```bash
git clone https://github.com/yourusername/senitel.git
cd senitel
```

### 2. Set Up Development Environment
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Create a Branch
```bash
git checkout -b feature/your-feature-name
# or
git checkout -b fix/issue-number
```

## Contribution Types

### Bug Reports
- Use clear, descriptive titles
- Include steps to reproduce
- Provide error logs and system info
- Specify Senitel version and Python version

### Feature Requests
- Explain the use case
- Describe expected behavior
- Suggest implementation approach if possible
- Consider backward compatibility

### Code Contributions
- Follow existing code style
- Add comments for complex logic
- Update documentation as needed
- Test changes thoroughly

## Code Guidelines

### Python Style
- Follow PEP 8
- Use meaningful variable names
- Keep functions focused and modular
- Add docstrings to functions

### File Organization
- Keep related functionality together
- One class per file when appropriate
- Use relative imports within the package

### Comments
```python
# Good: Explain the 'why', not the 'what'
# Block IPs that exceed alert threshold within window
if alert_count > threshold:
    block_ip(attacker_ip)

# Avoid: Obvious comments
# Increment counter
count += 1
```

## Testing

### Before Submitting
1. Test with multiple alert scenarios
2. Verify Telegram bot responses
3. Check service logs for errors
4. Test on target Ubuntu version
5. Validate configuration reload

### Test Checklist
- [ ] No syntax errors
- [ ] All imports work correctly
- [ ] Bot responds to commands
- [ ] Alert processing works
- [ ] IP blocking functions
- [ ] Services restart cleanly

## Documentation

### Update These When Applicable
- README.md - For user-facing changes
- user-manual.md - For operational changes
- Code comments - For technical details
- CHANGELOG.md - For version history

### Documentation Style
- Use clear, concise language
- Include examples when helpful
- Keep technical depth appropriate
- Link to related sections

## Pull Request Process

### Before Submission
1. Test thoroughly on Ubuntu
2. Update documentation
3. Add descriptive commit messages
4. Keep changes focused

### PR Description Template
```markdown
## Description
Brief explanation of changes

## Type
- [ ] Bug fix
- [ ] New feature
- [ ] Documentation
- [ ] Configuration

## Changes Made
- List specific changes
- Reference issue numbers if applicable

## Testing
- How was this tested?
- What environments tested on?

## Checklist
- [ ] Code follows style guidelines
- [ ] Documentation updated
- [ ] Tests pass
- [ ] No breaking changes
```

### Commit Messages
```
Concise summary (50 chars max)

Longer explanation if needed. Wrap at 72 characters.
Explain the problem being solved, not just the code changes.

Fixes #123
References #456
```

## Reporting Security Issues

**Do not open public issues for security vulnerabilities.**

Please report security issues privately by emailing the maintainers.

Include:
- Description of vulnerability
- Affected components
- Potential impact
- Suggested fix (optional)

## Code Review

### What to Expect
- Constructive feedback
- Questions about design decisions
- Suggestions for improvement
- No personal criticism

### Responding to Feedback
- Thank reviewers for their time
- Explain your reasoning if disagreeing
- Make requested changes or discuss alternatives
- Request re-review after updates

## Merge Criteria

PRs will be merged when:
1. Code follows project style
2. Tests pass and coverage maintained
3. Documentation is complete
4. At least one maintainer approves
5. All conversations resolved

## Development Tips

### Debugging
```bash
# View real-time logs
sudo journalctl -u senitel-monitor -f

# Check specific errors
sudo tail -100 /opt/senitel/monitor.log

# Test rules validation
suricata -T -c /etc/suricata/suricata.yaml
```

### Testing Changes
```bash
# Restart services
sudo systemctl restart senitel-monitor senitel-bot

# Verify status
sudo systemctl status suricata fail2ban senitel-monitor senitel-bot

# Test bot commands
# Send /test in Telegram
```

## Project Structure

Understanding the codebase:

- `bot.py` - Telegram bot command handling
- `monitor.py` - Alert processing and IP blocking
- `senitel_common.py` - Shared utilities and config loading
- `setup.sh` - Installation and service setup
- `config/` - Systemd service files and Suricata configs
- `docs/` - User and technical documentation

## Questions?

- Check existing issues and PRs
- Review documentation in `/docs`
- Open a discussion issue
- Contact maintainers

## Recognition

Contributors will be:
- Listed in project README
- Credited in release notes
- Thanked in commit messages

Thank you for making Senitel better! 🙏
