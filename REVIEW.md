# Reviewing a change to the cere plugin

A "no" blocks the merge until it is fixed or explained.

- [ ] **It ran.** The scenarios the change touches were run, and the end-to-end ones (`github-issue-triage-job`,
      `url-qa-mcp-service`, `no-real-key-in-sandbox`, `live-transcript-one-shot`) on devnet when skills, templates or the hook changed. Proofs
      are linked.
- [ ] **Triggers.** Each changed `description` still loads its skill from a natural request without naming it.
- [ ] **Real commands.** Every command, flag and SDK call exists in the `cere` release the text names
      (`cere <cmd> --help`, `help(cere.X)`).
- [ ] **No proposals as features.** Platform work in progress is described with its detection and fallback, and
      with no release promise.
- [ ] **No private links.** Nothing points into a private repository, internal docs or a page that does not
      answer 200; examples the skills rely on are copied into `examples/`. `scripts/check_links.py` passes.
- [ ] **One place for the network.** No new copy of the domain outside `skills/sandboxes/references/network.md`,
      the README and the templates' derivation; no real sandbox or node ids in examples.
- [ ] **Triggers stay narrow.** Positive and negative trigger scenarios in `evals/` still pass.
- [ ] **No key in a sandbox.** Every example uses a placeholder and an egress credential; nothing prints a
      token or a connect token.
- [ ] **Recipes verified.** New or changed framework pins were run in a sandbox.
- [ ] **Templates run as shipped.** `templates/job/run.py` and `templates/service/serve.py` still run unchanged
      against a trivial agent.
- [ ] **Skills short.** Long tables live in `references/`.
- [ ] **Version and changelog** bumped in all three manifests.
- [ ] **Validation passes.** `claude plugin validate .`, `python3 hooks/test_guard.py`,
      `python3 scripts/check_links.py` (CI runs them).
