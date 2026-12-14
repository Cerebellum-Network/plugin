# Working on the cere plugin

This repository is the `cere` plugin for Claude Code (and Codex: skills only), at its root, and the marketplace that
lists it. It helps developers build agents and apps that run on Cere. This file is for whoever changes the plugin.

## Layout

```
.claude-plugin/plugin.json          manifest (name, version)
.claude-plugin/marketplace.json     the marketplace: one plugin, source "./" (claude plugin marketplace add Cerebellum-Network/plugin)
.codex-plugin/plugin.json           the same plugin for Codex (skills only)
.agents/plugins/marketplace.json    the marketplace for Codex (codex plugin marketplace add <repo url>)
skills/<name>/SKILL.md              one skill per job: build-agent, sandboxes, inference, storage, verify
skills/<name>/references/*.md       detail a skill loads on demand
skills/inference/references/models.md   every model's job, input and output, as run on devnet
skills/build-agent/templates/       drivers Claude copies into the user's project (job/run.py, service/serve.py)
skills/build-agent/examples/        complete agents that ran on devnet, one per recipe, each with a README
skills/sandboxes/references/network.md   the only place the network's domain and endpoints are written
hooks/hooks.json                    PreToolUse guard against real credentials in sandboxes; SessionStart version check
hooks/guard_sandbox_secrets.py      the guard (standard library); hooks/test_guard.py tests it
hooks/check_versions.py             says when cere or the plugin is out of date
scripts/check_links.py              every URL answers 200, none points into a private repo
evals/<scenario>/                   prompt.md + graders/ (claude plugin eval format)
```

Everything at the root ships with the plugin (a marketplace install copies the repository). Keep large files out.
The setup prompt people paste into their agent (`https://docs.<domain>/agent-setup.md`) is published with the
developer docs, not from here; it installs this plugin with the two commands in the README's Install section, so
keep those working.

## Principles

- **The loop is the product.** A skill is done when Claude can build, deploy, run and prove an agent with it,
  not when the text reads well. Change a skill, run the scenario that exercises it.
- **Retrieval over embedded facts.** Flags, fields and models change. Skills point at `cere <cmd> --help`,
  the SDK's docstrings and the docs' `/llms.txt`. Embed only what is stable or what the docs do not say yet (a
  platform gap, a framework gotcha seen on Cere).
- **One place for the network.** Hosts are written `<host>.<domain>`; only `skills/sandboxes/references/network.md`
  spells out the domain (and the README, for people). Templates derive it from the login or `CERE_DOMAIN`; agent
  code reads `OPENAI_BASE_URL` and `PUBLIC_URL` from its environment.
- **No private links.** Everything a skill relies on is in this repository or on a public page. No links into
  private repositories, internal docs or internal names. `scripts/check_links.py` (repo root) enforces it in CI.
- **Released features only, with their version.** Name a CLI flag or SDK call only if the released `cere`
  (PyPI) has it. What is proposed but unreleased is named as such, with what to use today, and never with a
  release promise. Platform features still rolling out are described with how to detect them and the fallback.
- **Verified recipes.** A framework recipe states the pins it ran with on Cere. Don't add a recipe you have not
  run in a sandbox.
- **No key in a sandbox, ever.** Every example uses a placeholder and an egress credential, and the drivers never
  upload `.env`, key or credential files. The hook catches common leaks; the skills must not need it.
- **We ship no framework.** Templates are copied into the user's project and edited there; they use only the
  `cere` SDK and the standard library.
- **Short skills.** `SKILL.md` says when and how; tables and catalogues go in `references/`.
- **Cere terms, as the public docs use them.** account, deposit, bucket, sandbox, egress rule, egress proxy,
  secret, credential, connect token, sandbox ingress, usage record, access token, the Developer Console. Write
  "login token" or "access token", never internal token names.

## Change a skill

1. Edit `skills/<name>/SKILL.md` (frontmatter `name`, `description`: the requests that should load it).
2. Keep detail in `references/`; link with relative paths.
3. Add or update a scenario in `evals/`.
4. Run the checks below and the scenarios it touches.
5. Bump the version in `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json` and the marketplace entry
   (`.claude-plugin/marketplace.json`), and add a `CHANGELOG.md` line.

## Checks

```sh
claude plugin validate .                    # manifests, skills, hooks
python3 hooks/test_guard.py                 # the guard's cases
python3 scripts/check_links.py              # links answer 200, none private
```

Scenarios: [evals/README.md](evals/README.md).
