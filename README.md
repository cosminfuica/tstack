# tstack: unattended PR delivery and workflow audits

This fork of [t3dotgg/tstack](https://github.com/t3dotgg/tstack) keeps the
[unattended workflow](autonomy.md) and its delivery skills together. Use
`full-stop` for a verified, reviewed PR **without merging**. Use `full-send`
only when explicitly authorizing a merge and safe cleanup. Repository and
host restrictions still apply.

## Install or update

1. Review the fork and `autonomy.md` before installing. Use Python 3.9+
   on macOS or Linux. In the reviewed checkout run:

   ```sh
   python3 -I scripts/tstack.py install
   python3 -I scripts/tstack.py check
   ```

2. The installer copies `autonomy.md` to `~/.agents/` and `full-stop`,
   `full-send`, `babysit-pr` and `leaving-pr-comments` into both
   `~/.agents/skills/` and `~/.claude/skills/`. It installs the audit prompt
   and skill under `~/.omo/agent/` only. It leaves other skills and agent
   settings alone. Open a new chat for updated instructions.
3. For an update, review the candidate diff, run `python3 -m pytest -q tests`
   with pytest installed and `bun test ./skills/workflow-audit/history.test.mjs`
   for the synthetic history tests, then repeat step 1. Keep `origin` pointed at your
   fork; fetch upstream changes separately for review. Pulling a branch alone
   does not change installed skills.

Copies are independent of the checkout. The installer keeps releases under
`~/.local/share/tstack/versions/` and prints the previous release on upgrade.
To roll back, use the **new** installer: `python3 -I scripts/tstack.py rollback PATH`,
where `PATH` is the printed previous release directory. Older installers
cannot validate the new file layout. Rolling back to a release without the
audit leaves those files in place but no longer manages them.
`check` compares this checkout, the installed release and all live copies.
If a target has unknown edits, including an upstream reinstall, the
installer reports the path before replacing anything. Compare and reconcile
those edits rather than forcing an overwrite. Linked destinations are refused.

To restore missing files from the last installed snapshot, even without the
checkout, run:

```sh
python3 -I ~/.local/share/tstack/current/scripts/tstack.py repair
```

## Workflow audit in OmO

Start a new OmO chat with `/workflow-audit` or choose `$workflow-audit`
in T3. The audit runs only on request. It reviews the last 50 human-started
chats across projects, excluding the current thread, automated work and
duplicate fork history. It measures latency, verification, rework and
unnecessary interruptions, then ranks up to five improvements with evidence.
It does not implement changes.

| Example | Scope |
|---|---|
| `/workflow-audit compare` | Compare the latest 50 with the preceding 50. |
| `/workflow-audit 25 compare verification` | Compare two groups of 25, emphasizing proof of fixes. |
| `/workflow-audit this project` | Restrict the audit to the current project. |

The [skill](skills/workflow-audit/SKILL.md) uses OmO's Bun kernel to query
local T3 metadata read-only, then reads visible messages through T3. If
the database layout changes it falls back to the host tools. Outside T3,
it uses the local `coding-agent-sessions` skill and reports coverage limits.
The agent processes chat content in its current model context. No history
is bundled in this repo. The tests use synthetic data.

### Optional host checks

On a Mac with the separate OmO `unattended` extension, its local
`~/.agents/verification/autonomy/` kit, Bun, Claude Code and Codex, run:

```sh
bash ~/.local/share/tstack/current/scripts/check-hosts
```

This restores missing managed files, checks T3's local Queue preference if
present, and checks audit registration, synthetic history tests, the local
regression suite and offline host probes after a
binary or snapshot change. `--force` reruns the probes. A failed check is
not recorded as a pass. The kit, app settings and credentials are not part of
this fork. This is a session preflight, not a background service: to automate
it, instruct the agent in your own global rules to run it once before the
first implementation task in a new session. Investigate failures against the
installed version, preserve local edits, and rerun with `--force` after repair.

## Skills

| Skill | Say | What it does |
|---|---|---|
| `workflow-audit` | `/workflow-audit` | Review recent human conversations for improvements without changing anything. |
| `full-send` | "full send" | Takes a change to a merged PR with nobody watching: proves it, reviews it, files it, babysits it, merges it. |
| `full-stop` | "full stop" | Same as `full-send`, but stops when the PR is ready for you to merge. |
| `council` | "council" | Gets review from three models from different providers, and loops until they agree. |
| `sol-loop` | "sol loop" | Reviews a change with GPT Sol in a loop until both agents agree. |
| `file-pr` | "file a PR" | Files a short PR that leads with the problem, not an inventory of changes. |
| `takeover` | "take over" | Finishes someone else's PR, branch, or agent thread, and keeps their credit. |
| `babysit-pr` | "babysit" | Watches a PR through CI and review bots, and fixes the real findings. |
| `modernize` | "modernize" | Rebases an old PR and decides if it should still exist. |
| `catch-up` | "catch up" | Gets you back into an old thread: drops and cleans up obsolete work, or modernizes it and summarizes where it stands. |
| `leaving-pr-comments` | (automatic) | Formats comments that an agent posts on your behalf. |

The other skills below are available for individual installation. If copying
another skill, include the dependencies it uses:

- `full-send` and `full-stop` each use `babysit-pr`.
- `takeover` uses `modernize`, `file-pr`, `babysit-pr`, and `leaving-pr-comments`.
- `file-pr`, `babysit-pr`, `modernize`, and `catch-up` use `leaving-pr-comments`.

## Requirements

- An authenticated [GitHub CLI](https://cli.github.com) (`gh`).
- `python3` for `babysit-pr`'s `pr-wait` script.
- `council` and `sol-loop` need subagents on other providers' models. T3 Code
  does this with `delegate_task`. Otherwise you need a harness that can run
  those models.

## Make them yours

These are starting points. Edit them. Put personal settings, like which models
sit on your council, in your `CLAUDE.md` or `AGENTS.md`, so you can update the
skills without losing them.

## License

[MIT](LICENSE)
