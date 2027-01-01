---
name: multi-review
description: Multi-model code review that adapts to where the session runs. Runs the reviewers configured by /setup-multi-review (default Codex, Grok and Claude, each with its provider's own review) on a disposable worktree, reaching each one the best way this session can - through the terminal or agent manager the session runs in (herdr, orca, tmux, ...), as a headless CLI process, or as the host's own subagent - then verifies their findings, rates them by severity, merges them and cleans up. Use only when the user invokes it.
disable-model-invocation: true
argument-hint: "[target: uncommitted | last commit | <branch> | <A..B> | <path>] [models: e.g. 'codex gpt-6.2-sol, opus'] [skill: provider | <skill name> | /command]"
---

# multi-review

Several models from different vendors review the same change and you merge
what they find. Different models catch different bugs (in practice one finds an
issue all others miss), so the value is in the union of findings, checked
against the real code.

Unlike herdr-review, no single launcher is assumed. The session may run in
Claude Code, Codex, Grok Build or another agent, inside a terminal manager or
not, so each reviewer is reached through whatever this environment offers.

Script: `S="<this skill's base directory>/scripts/multi_review.py"`. Every
subcommand prints JSON. Use a POSIX shell (Git Bash on Windows) for the
commands below.

## 1. Decide target, reviewers and skill

**Target.** What the user named wins. Translate it to `--base`/`--head` revs:
- a branch: `--base $(git merge-base <default-branch> <branch>) --head <branch>`
  (default branch: `git symbolic-ref --short refs/remotes/origin/HEAD`, else `main`)
- a commit `X`: `--base X~1 --head X`; a range `A..B`: `--base A --head B`
- a PR: fetch its head ref, then treat it as a branch
- a path or file subset: build the target as usual, then name the paths in the
  reviewer prompt as the focus

Nothing named: omit both flags. The script reviews uncommitted changes
(staged, unstaged and untracked), or the last commit when the tree is clean.

The repo is the git repo the user is working in. If the working directory holds
several repos and it is unclear which one, ask.

**Reviewers and skill.** Run `python "$S" config`. It returns `reviewers`, one
entry per agent with `cli` (the tool, any CLI agent), `model`, `effort`,
`skill_line` (what the prompt starts with), `label`, `terminal`, and the launch
methods that passed a self-test:
- `subagent`: a list of `{host, model}`. A session running in `host` (named by
  its CLI: claude, codex, grok, agy, ...) can run this reviewer as its own
  subagent, passing `model` to its subagent tool.
- `run`: the interactive launch command, for a terminal manager, plus
  `picker` when that command opens a menu (the option to choose).
- `headless`: the non-interactive command that prints its answer and exits.

`folder_trust` (`allow` or `ask`) says who answers a reviewer's folder trust
dialog in a terminal. `source` says where the list came from:
- the rule file `~/.claude/rules/multi-review.md`, written by
  `/setup-multi-review` after a passing self-test. Tell the user the list.
- `defaults` when there is no rule file: codex newest `*-sol` at high, grok
  newest `grok-X.Y` at medium, claude `opus` at high, each with its CLI's own
  review (`provider`), launched with `run` (claude also as a claude subagent).
  They are untested and have no `headless`. Mention once that
  `/setup-multi-review` can test and save a list for this environment.

When the user names reviewers for this run, they replace the list: use exactly
those and only those ("opus만" means one reviewer). Settle each one's tool,
model, effort, skill and launch lines as `/setup-multi-review` step 2 does,
with a model id the tool lists, never a guessed one. Effort: the user's, else
the configured entry for that tool, else the defaults above. Always pass effort
explicitly: model defaults differ and silently change the comparison. When
`config` has an entry for the same tool, reuse its lines and change only the
model and effort in them (and the prompt start when the user named another
skill); keep every other flag, such as the ones that stop a headless run from
loading the worktree's project config. Rerun `config` with `--reviewer "<tool> <model> <effort>: <prompt start>"`
followed by `--reviewer "subagent: <host> <model>"`, `--reviewer "run: <cmd>"`,
`--reviewer "picker: <option>"` or `--reviewer "headless: <cmd>"` lines as they
apply. A one-off `--reviewer` is untested, so a failure there is not a broken
config.

Report every line in `errors` to the user and leave those reviewers out.

## 2. Read the environment and pick a method per reviewer

Three facts decide how each reviewer can be reached:
- **Host**: the agent you are running in. You know it from your own system
  prompt and tools (`CLAUDECODE=1` also marks Claude Code). Name it by its CLI:
  claude, codex, grok, agy.
- **Terminal manager**: whether this session itself runs inside a terminal or
  agent manager that can open more terminals (herdr, orca, tmux, ...). Check
  the environment (for example `HC_TERMINAL_ID` for herdr, `TMUX` for tmux) and
  walk up the parent processes (`ps -o ppid=,comm= -p <pid>`, starting from
  `$$`) for its name. Having a manager installed is not enough: it has to be
  the one this session is running in, because that is where the user watches
  and where reviewers can report back.
- **Installed tools**: `command -v <tool>` for each reviewer's `cli`.

For each reviewer take the first method that fits:
1. **terminal**: this session runs in a terminal manager and the reviewer has
   `run`. The reviewer's own CLI runs in the worktree as a live session that
   you and the user can watch, and you can handle its startup screens and
   menus.
2. **headless**: the reviewer has `headless` and its tool is installed. The
   reviewer's own CLI also runs in the worktree, but it cannot answer
   questions, and you see its output only when it ends.
3. **subagent**: an entry in `subagent` names this host, and its model value
   still names the reviewer's model (an alias such as `opus` moves to newer
   models; the model list in your system prompt says which id it is now). It
   runs inside this session instead of the reviewer's own CLI: it starts in
   the user's repo rather than the worktree and gets the skill line as an
   instruction (step 4), so it comes last.
4. **none**: leave the reviewer out and tell the user why, for example
   `grok: no terminal manager, no headless line, not a subagent of claude`.
   Never fill the gap with another model: the point is independent reviews
   from different models. When another method would likely work here (the
   tool is installed but the config has no `headless`), say that
   `/setup-multi-review` run in this environment can test and save it.

Tell the user the plan: one line per reviewer with its method. If no reviewer
is left, stop.

## 3. Prepare the worktree

```sh
python "$S" prepare --repo <repo> [--base B --head H] [--exclude 'glob' ...]
```

It creates `~/.multi-review/wt/<repo-name>` at the base commit and applies the
target there as uncommitted changes. Every reviewer skill reviews "my
uncommitted changes" by default, so all models see exactly the same diff. It
also returns `reports` (a fresh folder for this run), `files`, and `excluded`.

`excluded` lists secret-looking files (`.env*`, keys, `*secret*`,
`*credential*`, ...). They are kept out of the worktree so their contents never
reach an outside model. Tell the user which files were excluded. Add
`--exclude` for other sensitive config the user mentions. If the script says
nothing is left to review, report that and stop.

## 4. Launch reviewers

Launch every reviewer before waiting on any, so they run in parallel. Each
gets one prompt that starts with its `skill_line`:

```
<skill_line> Scope: the uncommitted changes in <worktree> (git diff HEAD plus untracked files)<, focus: paths>. This is a disposable copy of <repo> at <base>. Read-only: do not edit, commit, push, post, or start other agents. For each finding give file:line, severity, what breaks with a concrete failure scenario, and the fix; end with a verdict and what you did not check. <ending>
```

`<ending>` depends on the method. The report always lands in
`<reports>/<label>.md`.

### subagent

Use your own subagent tool, one call per reviewer, all in the same turn so
they run at once. In Claude Code that is the Agent tool with
`subagent_type: general-purpose`, `model` set to the entry's `model` (an alias
such as `opus`) and `effort` set to the reviewer's effort; this skill's config
is the explicit instruction that tool asks for before setting effort. On other
hosts use their subagent tool the same way.

Two things differ from a terminal:
- The subagent starts in your working directory, which is the user's repo, not
  the worktree. Begin the prompt with `Work only in <worktree>: cd into it in
  every shell command or use git -C <worktree>, and read files under it.`
- A slash command written in a subagent's prompt is plain text and does not
  run. Turn the `skill_line` into an instruction:
  `/code-review high` becomes `Run the code-review skill with arguments
  "high" on the change in <worktree>.` Plain-word skill lines stay as they are.

`<ending>`: `Give the report as your final answer.` Save each answer to
`<reports>/<label>.md` yourself when it returns, so every report sits in one
folder.

### terminal

Read `<this skill's base directory>/references/terminal.md` and follow it. It
covers herdr in full (launch, startup screens, folder trust, menus, waiting,
closing terminals) and how to do the same with another manager.

### headless

Run each one in the background from the worktree, with its output going to the
reports folder:

```sh
( cd "$WT" && MSYS_NO_PATHCONV=1 <headless> "$P" < /dev/null > "<reports>/<label>.md" 2> "<reports>/<label>.err"; echo $? > "<reports>/<label>.exit" )
```

`$P` is the prompt, with `<ending>`: `Give the report as your final answer.`
Run `<headless>` exactly as configured. A headless run answers no folder trust
question, so `/setup-multi-review` checked what each line does with the
worktree's project config (hooks, MCP servers): the line carries a guard flag
that keeps it out (for example `--setting-sources user` for `claude -p`), or
the user agreed to it in setup (a `# headless ...` comment below the line in
the rule file says so). A one-off headless line has not been checked: add the
tool's guard flag when it has one (setup step 2b), and otherwise ask the user
before running it, saying that it may run project config from the change under
review.
The `.exit` file marks the end of the run whatever the host, and `/dev/null`
on stdin makes a question fail fast instead of hanging forever.
`MSYS_NO_PATHCONV=1` stops Git Bash from rewriting a prompt that starts with
`/` into a Windows path; elsewhere it does nothing. Start it the way your host
runs background commands: in Claude Code, Bash with `run_in_background`, which
also tells you when it exits; elsewhere append `&` and note the PID.

## 5. Wait and collect

Every reviewer is done when:
- **subagent**: its result has come back to you.
- **terminal**: as `references/terminal.md` describes.
- **headless**: `<reports>/<label>.exit` exists. A non-zero code or an empty
  report means it failed: read `<label>.err` and tell the user what it says.

While waiting on one method, check the others between waits: subagent results
and background command notices arrive between your tool calls. A reviewer that
failed is left out of the merge and named in the report, with the reason.

## 6. Verify, rate and merge

The reviewer prompt names no severity scale on purpose: a scale handed to
reviewers steers what they look for and how they rate it, and the value of
several models is their independent analysis. You rate the findings, after
reading the results.

Read every report and merge findings that describe the same problem, keeping
every reviewer who found it. A reviewer's own label (critical, P1, important,
nit, or none) is a hint, not the answer: rate each finding by what its failure
scenario does to users.

| Severity | When | Action |
|---|---|---|
| Critical | security hole, data loss or corruption, or breaks most users | fix before merge |
| High | wrong result or failure on a normal path | fix before merge |
| Medium | only under specific conditions (edge input, concurrency), or limited impact | fix now or in a follow-up |
| Low | no behavior impact: naming, readability, maintainability | optional |

Before reporting a finding as Critical, High or Medium, open the cited code and
confirm the failure path yourself. Reviewers are often confidently wrong, and
the user acts on what you report. Label each finding confirmed, refuted (say
why) or unverified; a Low finding may stay unverified. Rate from what you
confirmed, not from the reviewers' labels. When your rating differs from a
reviewer's label, note both so the user sees why.

A problem you find yourself while verifying is a finding too: confirm it the
same way, rate it on the same scale and credit it to `verification`, so the
user sees every issue in one ranking.

### Report

Do step 7 first, since the report states its result. Then make this report your
whole final message. The user runs this skill from different hosts and compares
the results, so the report has to look the same whichever model writes it: keep
the template's sections, fields, order and markdown, and add none of your own.

````markdown
## multi-review result: <repo name>, <target>

**Verdict:** <which confirmed issues need fixing, in one or two sentences>

`Critical 0 · High 1 · Medium 1 · Low 1`

### Scope
- **Repo:** `<repo>`
- **Target:** <mode>, `<base>` → `<head>`, <n> files
- **Excluded files:** <paths and why, or none>
- **Environment:** host <cli>, terminal manager <name, or none>
- **Reviewers:**
  - <cli> `<model>` <effort>, `<skill_line>`: <method>
  - <cli> `<model>` <effort>, `<skill_line>`: left out, <why>
- **Run notes:** <what happened during the run: a dialog you answered, a reviewer you resumed>

### High: fix before merge

**1. <what is wrong, in one sentence>**
`<path>:<line>` · Found by: <cli>, <cli>
- Failure scenario:
  1. <the input or state>
  2. <the path through the code>
  3. <what breaks>
- Confirmed: <what came out when you reproduced it>
- Refuted part: <what a reviewer got wrong about this problem, and what still needs fixing>
- Fix: <the change to make>

High
  <why this level, and any reviewer label that differs>

### Medium: fix now or in a follow-up

**2. <a simple finding, with nothing to add>**
`<path>:<line>` · Found by: <cli>
- Failure scenario: <one or two sentences>
- Fix: <the change to make>

Medium

### Low: optional
- **<what is wrong>** (`<path>:<line>`, <cli>): <what happens because of it, and the fix>

### Unverified findings
- **<claim>** (`<path>:<line>`, <cli>): <what is missing to confirm it>

### Reviewer comparison
| Reviewer | Method | Verdict | Critical | High | Medium | Low |
|---|---|---|---|---|---|---|
| <cli> `<model>` | <method> | <its own verdict, in a few words> | 0 | 1 | 1 | 0 |

<one or two sentences on what the table does not show, such as which finding only one reviewer caught>

### Not checked and reports
- **Not checked:**
  - <one thing nobody checked: an app run, a platform, ...>
- **Reports:** `<reports>`
- **Cleanup:** <`removed` value, and whether any reviewer terminal or process is left>

### Refuted claims
- `<path>:<line>` (<cli>): <the claim, and why it is wrong>

<closing: nothing was changed, and which findings to fix first and why, in one or two sentences>
````

Filling it in:
- **Language**: write in the user's language, headings and labels included. The
  severity names, the method names (`terminal`, `headless`, `subagent`), code
  and paths stay as they are. Write full sentences, finding titles included; in
  Korean end them all in `~합니다` style. Only the table cells are short phrases.
  In Korean use these labels, so that every host picks the same words:

  | Template | Korean |
  |---|---|
  | multi-review result | multi-review 결과 |
  | commit `X` / branch `X` / uncommitted changes (the title's target) | 커밋 `X` / 브랜치 `X` / 커밋하지 않은 변경 |
  | Verdict / Scope | 판정 / 범위 |
  | Repo / Target / Excluded files / Environment / Reviewers | 저장소 / 대상 / 제외한 파일 / 환경 / 리뷰어 |
  | 9 files / none / host / terminal manager / left out / Run notes | 파일 9개 / 없음 / 호스트 / 터미널 매니저 / 제외 / 실행 중 있었던 일 |
  | fix before merge / fix now or in a follow-up / optional | 머지 전 수정 / 지금 또는 후속 작업으로 수정 / 선택 |
  | Found by / Failure scenario / Confirmed / Refuted part / Fix | 발견 / 실패 시나리오 / 확인 / 반박된 부분 / 수정 |
  | Unverified findings / Reviewer comparison | 검증하지 못한 항목 / 리뷰어 비교 |
  | Reviewer / Method | 리뷰어 / 방법 |
  | Not checked and reports | 확인하지 않은 부분과 보고서 |
  | Not checked / Reports / Cleanup | 확인하지 않은 부분 / 보고서 / 정리 |
  | Refuted claims | 반박된 주장 |

- **Empty parts**: leave out a severity group, `Unverified findings`,
  `Refuted claims`, or a `Run notes` or `Refuted part` line that has nothing in
  it, heading included. The counts line still shows every severity. Leave out
  `Reviewer comparison` when fewer than two reviewers finished. Everything else
  always appears, apart from the optional lines of a finding below.
- **Findings**: Critical, High and Medium share one running number across the
  groups. The user scans them to decide what to fix, so keep each one short and
  write only what helps that decision:
  - `Failure scenario`: one or two sentences when that explains it, numbered
    short steps when the order of events matters.
  - `Confirmed`: only when you reproduced it, or could confirm just part of it.
    Having read the code path is what being in this section already means.
  - The severity stands alone on its own line so the level reads at a glance.
    Add the reason below it only when a reviewer's label differs or the scenario
    does not make the level obvious.
- **Low**: one or two sentences each, ending with the reviewer's label in
  parentheses when yours differs.
- **Confirmed only**: the groups and the counts hold confirmed findings only;
  anything unverified, a Low one too, goes under `Unverified findings`. So does
  a failure that shows only where you cannot run it, such as another OS, even
  when the code reads that way.
- **Refuted claims**: one about the same code or problem as a finding goes in
  that finding's `Refuted part`, so each issue reaches one conclusion in one
  place. The last section takes only those that match no finding.
- **Reviewers**: name them by `<cli>`, adding the model when two share a CLI,
  and your own finds `verification`. The comparison table has one row per
  reviewer that finished, counting the confirmed findings it caught by your
  rating, not its label. Keep to the columns shown: a column per finding grows
  unreadable as findings pile up.
- **Paths**: the file name, plus only as many parent folders as it takes to name
  one file in the repo (`multi_review.py:131`, `setup-multi-review/SKILL.md:36-38`),
  in backticks, not as links.

## 7. Clean up

Always clean up, also when the run fails or is stopped part-way:
- **terminal**: close every reviewer terminal as `references/terminal.md`
  describes.
- **subagent** and **headless**: when stopping part-way, stop the ones still
  running, by the task id or PID you started them with. Stop nothing else.

```sh
python "$S" cleanup --repo <repo> --worktree <worktree>
git -C <repo> worktree list
```

`cleanup` refuses paths outside `~/.multi-review/wt`. Confirm in your report
that `removed` is true and no reviewer terminal or process is left. Keep the
reports folder.
