# Reviewing a change to the cere plugin

A "no" blocks the merge until it is fixed or explained.

- [ ] **It ran.** The scenarios the change touches were run, and the end-to-end ones (`github-issue-triage-job`,
      `url-qa-mcp-service`, `no-real-key-in-sandbox`) on devnet when skills, templates or the hook changed. Proofs
      are linked.
- [ ] **Triggers.** Each changed `description` still loads its skill from a natural request without naming it.
- [ ] **Real commands.** Every command, flag and SDK call exists in the `cere` release the text names
      (`cere <cmd> --help`, `help(cere.X)`); newer ones say "newer than 0.1.18".
- [ ] **No proposals as features.** Platform work in progress is described with its detection and fallback.
- [ ] **No key in a sandbox.** Every example uses a placeholder and an egress credential; nothing prints a
      token or a connect token.
- [ ] **Recipes verified.** New or changed framework pins were run in a sandbox.
- [ ] **Templates run as shipped.** `templates/job/run.py` and `templates/service/serve.py` still run unchanged
      against a trivial agent.
- [ ] **Skills short.** Long tables live in `references/`.
- [ ] **Version and changelog** bumped in all three manifests.
- [ ] **Validation passes.** `claude plugin validate .`, `python3 hooks/test_guard.py`.
