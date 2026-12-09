# Cere plugin for Claude Code

The `cere` plugin lets Claude build agents and apps that run on Cere: it picks the agent's shape, writes it with a
known framework, deploys it to a Cere sandbox with Cere inference and storage, runs it and proves it worked from
the platform's own records. What it contains and how to use it: [plugins/cere/README.md](plugins/cere/README.md).

## Install

You need Claude Code 2.1 or newer, and for the agents themselves `pip install cere==0.1.18` and `cere login`
(see the plugin README).

**From GitHub**

```
/plugin marketplace add Cerebellum-Network/plugin
/plugin install cere@cere
```

**Without GitHub access: from a folder or a zip**

Get the repository as a folder (a clone, or an unpacked zip of it: `marketplace add` takes a folder or a
`marketplace.json`, not a `.zip`) and add that folder as a marketplace:

```
/plugin marketplace add /path/to/cere-plugins
/plugin install cere@cere
```

or from a shell:

```sh
claude plugin marketplace add /path/to/cere-plugins
claude plugin install cere@cere
```

To try it for one session without installing, load the plugin folder, or a zip of it, directly:

```sh
claude --plugin-dir /path/to/cere-plugins/plugins/cere
claude --plugin-dir cere-plugin.zip        # zip of the plugins/cere folder's contents
```

Make the zip with `cd plugins/cere && zip -r ../../cere-plugin.zip . -x 'evals/results/*'`.

Check it loaded: `/plugin` lists `cere`, and asking "what can the cere plugin do?" names its skills.

## Update and remove

```
/plugin marketplace update cere
/plugin uninstall cere@cere
```

## Layout

```
.claude-plugin/marketplace.json   the marketplace "cere", one plugin
plugins/cere/                     the plugin: skills, hook, templates, evals (see its AGENTS.md to change it)
```
