# Working on the cere plugin

This folder is the `cere` plugin for Claude Code (and Codex: skills only). It helps developers build agents and
apps that run on Cere. This file is for whoever changes the plugin.

## Layout

```
.claude-plugin/plugin.json          manifest (name, version)
.codex-plugin/plugin.json           the same plugin for Codex (skills only)
skills/<name>/SKILL.md              one skill per job: build-agent, sandboxes, inference, storage, verify
skills/<name>/references/*.md       detail a skill loads on demand
skills/build-agent/templates/       drivers Claude copies into the user's project (job/run.py, service/serve.py)
skills/build-agent/examples/        complete agents that ran on devnet, one per framework recipe
hooks/hooks.json                    PreToolUse guard against real credentials in sandboxes
hooks/guard_sandbox_secrets.py      the guard (standard library); hooks/test_guard.py tests it
evals/<scenario>/                   prompt.md + graders/ (claude plugin eval format)
```

The marketplace that lists the plugin is `../../.claude-plugin/marketplace.json`.

## Principles

- **The loop is the product.** A skill is done when Claude can build, deploy, run and prove an agent with it,
  not when the text reads well. Change a skill, run the scenario that exercises it.
- **Retrieval over embedded facts.** Flags, fields and models change. Skills point at `cere <cmd> --help`,
  the SDK's docstrings and https://docs.compute.dev.ddcdragon.com/llms.txt. Embed only what is stable or what
  the docs do not say yet (a platform gap, a framework gotcha seen on Cere).
- **Released features only, with their version.** Name a CLI flag or SDK call only if the released `cere`
  (PyPI) has it; say "newer than 0.1.18" for what is merged but unreleased. Platform features still rolling out
  (the `*` egress rule, the ingress relay) are described with how to detect them and the fallback.
- **Verified recipes.** A framework recipe states the pins it ran with on Cere. Don't add a recipe you have not
  run in a sandbox.
- **No key in a sandbox, ever.** Every example uses a placeholder and an egress credential. The hook enforces the
  obvious cases; the skills must not need it.
- **We ship no framework.** Templates are copied into the user's project and edited there; they use only the
  `cere` SDK and the standard library.
- **Short skills.** `SKILL.md` says when and how; tables and catalogues go in `references/`.
- **Cere terms.** sandbox, bucket, egress rule, secret, credential, connect token, usage record, the Developer
  Console (see ddc-node `docs/developers/AUTHORING.md`).

## Change a skill

1. Edit `skills/<name>/SKILL.md` (frontmatter `name`, `description`: the requests that should load it).
2. Keep detail in `references/`; link with relative paths.
3. Add or update a scenario in `evals/`.
4. Run the checks below and the scenarios it touches.
5. Bump the version in `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json` and the marketplace entry, and
   add a `CHANGELOG.md` line.

## Checks

```sh
claude plugin validate .                    # manifests, skills, hooks
python3 hooks/test_guard.py                 # the guard's cases
```

Scenarios: [evals/README.md](evals/README.md).
