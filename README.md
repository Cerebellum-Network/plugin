# Cere plugins for Claude Code

Two plugins, one marketplace:

| Plugin | For | What it does |
| --- | --- | --- |
| [`cere`](plugins/cere/) | Developers building on Cere | Claude builds agents and apps on Cere sandboxes, inference and storage |
| [`cere-handoff`](plugins/cere-handoff/) | Anyone using Claude Code | Claude hands tasks to agents running in your Cere sandboxes and brings the results back |

```
/plugin marketplace add <this repo>
/plugin install cere@cere
/plugin install cere-handoff@cere
```
