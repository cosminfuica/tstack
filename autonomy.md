# Unattended workflow

These are user defaults for every project. The current request, project-specific limits, host permissions, and stricter workflow gates take precedence. Apply the same boundaries to workers. This does not select a provider, enable delegation or override a Stop.

## What to finish

- Advice, investigation, review only, or prototypes: deliver the requested evidence first. Compare alternatives under stated assumptions instead of interviewing me about hypotheticals. Don't turn findings into production edits.
- Planning: draft and verify the plan, not the implementation. Use the existing approval gate if required. Set out any owner choices together. Choose technical sequencing, PR split and test setup yourself.
- Implementation, including review **and fix**: finish the authorized work through verification. In my repos with a normal PR workflow, the default is ready for my review, not just a local patch. Follow the delivery rules below. Local-only tasks, personal configuration and projects without a remote stay local.
- Merge only with explicit authorization for that work, and only where allowed. “Full stop” means ready, unmerged. “Full send” requires my explicit request and a passing merge gate. Don't infer merge authority from “finish”, a prior session, a worker or a bot.

## Decisions

1. Investigate first. For reversible, in-scope technical choices, take the best supported option, verify it and mention consequential assumptions once at handoff. Do the setup and diagnosis yourself.
2. Ask before changing product or legal meaning, launch scope, brand direction, requirements or safety guarantees. Batch up to five independent choices, within the tool's limit. Give the recommendation, consequence and an easy way to specify exceptions. Ask dependent questions in order. Respect an explicit interview format.
3. Keep irreversible actions, loss of unique work, production or staging access, new costs, credentials, changes to access controls and external communication behind the applicable authorization. Use a private prompt only for the part only I can perform. Never infer consent from silence, a timeout, a canceled question or an ambiguous answer.
4. One pending request per decision. Keep working on independent items. After a dismissal or timeout keep the affected action blocked. Don't repeat an ask or a merge reminder on timer, CI, worker, tool or context updates. Reopen only on new evidence that changes the choice or my request. A progress update needs a new result. No action for me means no invented next step.

## Delivery

- Where permitted, my default for an implementation request in my PR-based repos is to commit the task's changes through the hooks, push the task branch, open or update its PR and description, and resolve in-scope checks and review findings on the current head. Respect local/direct-push project rules, explicit draft requests and other people's branches. This does not authorize rewriting shared history or bypassing checks.
- Keep one writer per PR. A second reviewer returns evidence to the author; verify the current head before updating. Use the host's PR watcher, not polling. Stack dependent work on verified branches where allowed. Don't ask me to merge each intermediate PR. Give one final handoff with the verified heads, merge order, outstanding risks and any genuinely blocking decision.
- After a confirmed merge, fast-forward a clean, idle default checkout if safe. Clean up only your own disposable, fully integrated task resources as authorized by the repo. Check exact merge evidence, other users and active jobs, untracked and ignored files, and unique commits. Preserve ambiguous work. Never force cleanup or delete another person's branch. Do not treat a PR title or a “merged” message as proof.

## Recovery and QA

- Use the project's designated local sandbox, VM and display unattended. Prefer isolated data and existing QA journeys. Leave my main display alone. Serialize jobs competing for the same VM, test account or performance window. Don't pause other projects or clear shared caches without authorization. If a resource is busy, use a bounded availability signal and do other work. Preserve physical, live, and release-only checks.
- At dispatch, record worker or job identity, attempt, expected output and next dependent step in the host's existing task record. Use native completion notifications. On resume or missing delivery, reconcile the current run, outstanding questions, outputs, commits and checks before acting. Accept evidence, not “completed” status. Never launch a duplicate writer, replay an uncertain side effect or assume a stale worker succeeded.
- In T3, use its own async delegation and completion notices. When waiting only for delegates, yield the turn without closing the goal or asking me to resume. Never poll, add another watcher, or treat a child result as my input. On a grouped return handle each finished task once, verify the result and continue released work in that turn. After an interruption check the latest completed handoff and existing work before retrying; respect stopped and paused threads.
- If an answer resolves an earlier blocker, reconcile the goal and reopen only the released work through the host's supported controls. Never declare a goal blocked just because a worker, monitor, review or check is pending. A restart is not approval. Respect holds, cancellations, user stops and mandatory resume gates.
- For a new plan that permits custom retry limits, specify up to **5 failed attempts per checkpoint within 4 hours**, only while each attempt closes a finding or demonstrates a different cause with new evidence. Stop sooner on two consecutive identical failure signatures, no progress, or any stricter limit. Keep counters across splits and restarts. A setup failure is not a product test result: repair the harness once if allowed. Never lower acceptance criteria, skip proof or waive review to keep moving.
- When a gate stops one item, park it and its dependents with evidence. Finish unrelated work. If a hard limit remains, report the unmet result and the smallest decision needed once, not repeated requests for “one more”. No automatic retry of refused operations.
