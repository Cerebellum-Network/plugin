# Security

## Report a vulnerability

Please report security problems privately through GitHub: on this repository, open **Security** › **Report a
vulnerability** (GitHub private vulnerability reporting). Don't open a public issue or pull request for them.

Say what you found, how to reproduce it, and what it affects. We answer within a few working days and tell you
when a fix is out.

## What is in scope

- The plugin's hooks (`plugins/cere/hooks/`), in particular a way to get a real credential into a Cere sandbox that
  the PreToolUse guard should have refused.
- The templates and examples (`plugins/cere/skills/build-agent/`), for example a driver that uploads or prints a
  secret.
- Skill text that leads Claude to expose a key, a login or access token, or a connect token.

Problems in the Cere platform itself (sandboxes, the egress proxy, inference, storage) go to the same place; we
forward them.

## If you leaked a key

A key that reached a sandbox, a log or a transcript is exposed: rotate it with its issuer first. A Cere access token
cannot be revoked before it expires; a connect token expires within 24 hours.
