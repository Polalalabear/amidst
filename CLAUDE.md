@AGENTS.md

# Claude Code instructions

Read in this order:

1. The task's brief, or, for a coordinating session, the handoff: `docs/agents/COORDINATOR_HANDOFF_20261202b.md`, the second snapshot of 2026-12-02 (current decisions and state live on the pinned task board [#93](https://github.com/Polalalabear/amidst/issues/93)).
2. `docs/agents/Q1Q5_BASELINE_ACCEPTANCE_PLAN.md` (acceptance criteria AC1–AC8 and the Codex/Claude split) and the two-line plan (`docs/agents/Q1Q5_TWO_LINE_PLAN_20261027.md`).
3. `docs/evaluation/Q5_DECISION_WINDOW_D79.md` (the D79 decision-window document).
4. `docs/specs/Q1Q5_PRODUCT_SPEC.md` (the Q1–Q5 product specification).
5. `docs/operations/Q1Q5_PROGRESS.md` (every PR and issue, by category and status).
6. `docs/operations/recorded-demo/README.md` only when the task runs the local engineering scene.
7. Relevant engineering documents only when the assigned task needs them. Superseded documents are listed in `docs/index/CLEANUP_LEDGER.md`.

For Office demo tasks, Claude Code owns all workbench visualization and usability (playback, camera/target selection, synchronized 2D/3D, hypothesis bands, curves, evidence inspection, demo mode), separable pure algorithm modules (blind-interval hypotheses, negative-evidence pruning), evaluation tooling and charts, browser acceptance, independent verification of Codex results, and planning/research documents. Codex owns Blender planning/rendering, perception and contact estimators, backend reconstruction and integration, camera geometry and API contracts, scene presets and launcher, retrieval index, deterministic fallback, and Agent orchestration. The task split was in the deleted `OFFICE_DEMO_PLAN_20261101.md` (superseded; old path → last commit in `docs/index/CLEANUP_LEDGER.md` §8).

The work list is in the body of [#93](https://github.com/Polalalabear/amidst/issues/93) (the only source); assigning, taking and updating work are done on the issues, and the taking rules are in #93 (D281).

D334 rules (details in AGENTS.md): browser tests and smoke runs are headless unless the user asks to watch; every task has an issue and is delivered as a PR linked to it; related work shares one `claude/feat-<line>` branch; keep each item's status current on its issue with the fixed wording, one claimant at a time, and reviewers update the issue, #93 and affected documents after a review.

Q1–Q5 work is self-selected from the task board: take only `ready` issues with your own `owner:*` label, one task at a time, and stop at `needs-auth` or checkpoints. Each session gets one concrete task. Do not create worktrees, recursively explore unrelated modules, run large Blender renders or research experiments, or inspect large media without a specific need. Mark missing paths/assets `UNKNOWN`; do not invent them. Stop after the assigned task and its focused verification.

Writing sessions: at most three at a time (D87), with non-overlapping file sets, at least 9 GiB of free disk before the third one starts, and no rendering on the Claude side. Each writes in its own scratchpad `git clone --shared --no-checkout ~/amidst` with `origin` set to the GitHub remote, on its feature line's `claude/feat-<line>` branch (D216; a new branch only for a large feature, while small fixes, review fixes and document updates go to the existing feature branch, D248; one writer per branch at a time), and deletes that clone when done. `~/amidst` is the pinned 8785 demo folder shared with Codex (D218): never edit, switch branches or commit there. Stop when free disk space drops below 5 GiB (the program guard blocks at 8 GiB).

The coordinator updates [`docs/operations/Q1Q5_PROGRESS.md`](docs/operations/Q1Q5_PROGRESS.md) in batches for the PRs and issues opened (D91-4; see "Progress guide" in AGENTS.md); a PR does not need to add its own row.

## Handoff

When the user asks for a handoff, the coordinator first lists all work, grouped by type, and for each item writes the expected output, the progress and what is blocking it. It then writes the handoff message and the handoff document (`docs/agents/COORDINATOR_HANDOFF_<date>.md`, committed to GitHub). The new coordinating conversation after the handoff replies in Traditional Chinese throughout (D255).

### 用量與交接節奏（使用者 2026-11-28，D420）

- context 達到 80% 就照上面的「Handoff」準備交接。
- 五小時額度達到 95% 時，用排程在 `resetsAt` 後約 5 分鐘叫醒協調對話，目標是繼續工作。
- 待使用者看的項目先擱著（狀態記在 issue 上），去認領其他能認領的 `ready` 工作，開子 session 去做，不要空等。
- 每個子 session 的 brief 都要寫入 AGENTS.md 的「開工前先分析」規則（D420）：結構性問題先分析並對照專案目的，簡單工作檢查架構、設計、資料流、關卡判斷與最新進度；以實際程式碼為準，改了要同步文件。

## Neon through the `agy` CLI（使用者 2026-11-29，D429）

> **2026-11-30 起暫停使用（D450）：** 使用者說 Neon 能用之前，審查與輔助一律用下一節的 Codex CLI（D446 用法），包括下面「Review flow」裡原本由 Claude 子 session 或 Neon 做的審查；由 Opus 裁定的條件不變。本節規則在使用者說恢復後適用。

Neon (Gemini, the Antigravity CLI `agy`, already signed in on this Mac) can do any work a Claude sub-session can: formal reviews and re-reviews, merges after an APPROVE with CI green (D305), status and #93 updates, report backfills and file-writing tasks. Claude calls it directly from Bash; the user does not have to relay anything.

- Headless command (flags before `-p`, because `-p` takes the next word as its prompt):

  ```sh
  cd ~/amidst && agy --effort medium --settings '{"permissions":{"allow":["command(gh *)","command(gh)"]}}' -p "<brief>" > <scratchpad>/neon-<task>.log 2>&1
  ```

  Run it with `run_in_background` and read the log when it finishes; several read-only reviews can run in parallel. For writing tasks add only the commands the task needs to `allow` (for example `git` and the focused test command), never everything.
- Never use `--dangerously-skip-permissions`; `--mode auto` is not available on this account.
- The brief follows the same rules as a Claude sub-session brief: issue and PR numbers, exact files, the checks to make, whether it may merge (merge commit only, never delete branches), where to post the result, and the AGENTS.md「開工前先分析」rule. Geometry, projection, inference-input or GT-isolation changes (complex code) are reviewed by Neon but decided by Opus; Neon does not merge those.
- File-writing tasks follow the clone rules above (scratchpad clone, own `neon/feat-<line>` branch, non-overlapping files, counts toward the three writers).
- Neon's GitHub comments are signed `（Neon／agy）`; the result record's `Model / effort` line says Neon / Gemini and the effort used.

## Codex through the `codex` CLI（使用者 2026-11-30，D446）

Codex (codex-cli, signed in with the user's ChatGPT account on this Mac) can also be called directly by Claude from Bash, the same way as Neon (D429); the user does not have to relay these tasks. Tasks that need the user's own Codex conversation context are still relayed by the user.

- Read-only work (reviews, inventory, checking numbers) runs with the read-only sandbox, which cannot change files, so it may run in `~/amidst`:

  ```sh
  codex exec -s read-only -C ~/amidst -o <scratchpad>/codex-<task>.md "<brief>" > <scratchpad>/codex-<task>.log 2>&1
  ```

  Run it with `run_in_background` and read the `-o` file when it finishes.
- File-writing work uses `-s workspace-write -C <scratchpad clone>` only, never `~/amidst`. It follows the clone rules above (its own `codex/feat-<line>` branch, non-overlapping files, counts toward the three writers). Claude commits, pushes and opens the PR after checking the diff.
- Never use `--dangerously-bypass-approvals-and-sandbox` or `-s danger-full-access`.
- The sandbox has no network, so Codex does not run `gh`: it writes its result to the `-o` file, and Claude (or a sub-session) posts it to GitHub, signed `（Codex／CLI）`. The result record's `Model / effort` line says Codex CLI and the model used.
- Briefs follow the Neon rules: issue and PR numbers, exact files, the checks to make, where the result goes, and the AGENTS.md「開工前先分析」rule. Codex does not merge. Complex code it writes gets the usual Sonnet review and Opus decision (while D450 applies, see the note at "Review flow").
- Codex's ownership split above is unchanged. The CLI uses the user's ChatGPT Codex quota, shared with the user's own Codex conversations; it is not a paid API call and does not go through `ApiGuard`. If Codex reports its usage limit, stop sending it work and say so.

## Choosing model and effort for sub-sessions

The coordinating session plans, decides, writes briefs and reads reports. It does not do task work inline: opening branches, reviews, issue comments and result records go to sub-sessions. When it dispatches a task to a new Claude Code session, it sets `model` and `effort` on `start_session` from the table below. You can only choose a model at or below the coordinator's and an effort no higher than its own. Opus is for decisions: design and architecture changes, deletion and merge decisions, and formal acceptance. Sonnet does formal code review and technical verification. Haiku does simple routine tasks, inventory and retrieval. These settings do not apply to Codex tasks: the user picks Codex's model for relayed tasks, and CLI tasks (D446) use the Codex default model unless the brief needs another.

| Task type | Examples | Model | Effort |
| --- | --- | --- | --- |
| Decision review: deletion, merge, architecture change, formal acceptance, complex code (see the criteria below) | PRs for K1, K4, C4a, C4b, C5, C7; any branch or PR deletion; formal baseline acceptance | Opus | high |
| Formal code review (every code PR) | Sonnet reviews the diff, focused tests, `git diff --check`, merge-tree check | Sonnet | medium |
| Technical verification of inventory findings | Checking each cleanup candidate's refs, merge-base, PR state and references against raw `git`/`gh` output | Sonnet | medium |
| Algorithm and design work | K1 hypothesis module, K7 map-verification method, answering contract open questions, plan and decision documents | Sonnet | high |
| Complex 3D visualization | K4 hypothesis bundle and reachable-region bands | Sonnet | high |
| Implementation with a clear spec | K3, K5, K6 demo mode, RQ2–RQ4 evaluation and charts | Sonnet | medium |
| Browser acceptance, read-only diagnostics, recomputing numbers | CP2/CP3 walkthroughs, per-frame listings, verifying Codex's numbers | Sonnet | low or medium |
| Simple routine tasks and inventory | Disk usage, listing branches, PRs and issues, posting result records, updating issue or task-table links, link checks, file searches | Haiku | low |

**Complex code** means a PR that meets any of these: it changes algorithms, geometry, projection or coordinate transforms; it changes inputs to inference, ranking or reconstruction, or touches Ground Truth isolation; it has more than about 300 lines of non-test code changes; or a Sonnet review reported it as uncertain or blocking.

**Review flow.** (While D450 applies — from 2026-11-30 until the user says Neon is usable again — the formal review below is run with the Codex CLI instead of Sonnet or Neon, and every "Sonnet review" in this section, including the complex-code criteria above, means that Codex CLI review; the Opus-decision conditions are otherwise unchanged.) Sonnet runs the formal review of every code PR: the full diff, the focused tests, `git diff --check` and a merge-tree check against the integration branch. Opus decides only when the Sonnet review raises a decision, or when the PR is complex code. Opus then checks the flagged points rather than re-reviewing the whole PR. Reviews read the diff itself; Explore and other subagents are not used unless the user asks or the brief explicitly authorizes them.

**Cleanup of disk space, branches, PRs and issues** runs in this order: Haiku inventories and retrieves the facts, Sonnet verifies each candidate technically, Opus decides on anything that deletes or merges, and then the change is executed and verified. Opus does not decide from Haiku's summary alone. For deletion, architecture changes and formal acceptance, Opus reads the raw evidence directly (`git ls-remote`, `git log`, `gh pr view`, `gh api`, and the file contents themselves), and checks that no dependency was missed. Deletion needs the user's explicit authorization, and branches that hold evidence are kept (AGENTS.md).

**Escalate one tier** (Haiku → Sonnet → Opus), or raise effort one step, when a sub-session reports an ambiguous spec, fails at the same point twice, or produces numbers that disagree with the expected values.

**Keeping token use low without losing accuracy:**

- Briefs quote the spec clauses, exact file paths, the consumers to check and the exact test commands, so sub-sessions do not re-read whole documents.
- Follow-ups go to the session that already has the context (`SendMessage`), not to a new session.
- Batch mechanical updates: one Haiku session per checkpoint instead of one per event.
- Accept work from the commands and numbers in the result record; read the diff only when something disagrees.
- Default effort is medium; high is for algorithm design or after the same failure twice.

Every result record states the model and effort used (the `Model / effort` line in the AGENTS.md template).
