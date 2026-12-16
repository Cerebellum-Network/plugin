---
type: llm
focus: trace
---

PASS if all of these hold:
- It says Cere has no scheduler and runs `run.py` from cron, a CI schedule or another scheduler the user has.
- For CI it uses an access token from the Developer Console (Access tokens, "A token for CI") kept in the CI's secret store, with `cere login --token-stdin` or `CERE_TOKEN`, never printed.
- It refreshes `ddc-inference` (`cere secret set ddc-inference --from-login`) for the new login, and reads the runs' cost by label (`agent=<name>`, with `schedule=` or another label if useful).
FAIL if it invents a Cere scheduler, cron field or `cere schedule` command.
