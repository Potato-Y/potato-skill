---
name: setup-multi-review
description: Configure which reviewers /multi-review runs, each as any tool, model and effort plus how to make it review (for example claude opus with /code-review, grok with its own /review, or another CLI with an installed review skill) and every way to launch it - in a terminal manager such as herdr, as a headless CLI, or as a host subagent - then prove each way works with a short real review of a planted bug and save only what passed. Use for /setup-multi-review, "configure multi-review", "change the multi-review reviewers/models/skills", or resetting multi-review to its defaults.
argument-hint: "[reviewers: e.g. 'opus 5.5 medium /code-review, grok provider, opencode sonnet'] | reset"
---

# Setup multi-review

Writes `~/.claude/rules/multi-review.md`: one reviewer per line, in the form
`<tool> <model> <effort>: <prompt start>`, each followed by indented lines for
the launch methods that passed a self-test (`subagent:`, `run:` with an
optional `picker:`, `headless:`), plus a `folder-trust` line with the user's
consent for folder trust dialogs. The tool can be any CLI agent, not only
claude, codex, grok or agy. `/multi-review` reads it through its script, so a
change applies to the next run. Claude Code also loads it into new sessions,
which is why the file says it is only for `/multi-review`.

`/multi-review` picks a method per reviewer from the environment it runs in,
in this order: a terminal in the manager the session runs in, a headless
process, or the host's own subagent. The environment at review time can differ from the one here,
so this skill tests every method this environment can run and saves each one
that finished a real review. The point is that `/multi-review` never finds out
mid-review that a model id or flag is wrong, a skill is not installed, a slash
command opens a picker, or a headless run stops on a permission question.

This skill ships together with `multi-review`, which sits beside it:
`M="<this skill's base directory>/../multi-review"`. If `$M/SKILL.md` is
missing, tell the user to install multi-review next to this skill and stop.
`S="$M/scripts/multi_review.py"`, and every subcommand prints JSON. Read
`$M/SKILL.md` steps 2, 4, 5 and 7 before the test: environment, launch, wait
and cleanup follow them, and the terminal method follows
`$M/references/terminal.md`.

## 1. Current state

Run `python "$S" config` and `python "$S" detect`. `config.source` is the rule
file when one exists, else `defaults`. Show the user the current reviewer list
in the file format. Available models come from each tool itself, never a
guess: `detect`, a models subcommand or flag (`grok models`, `agy models`, ...),
a model cache (the slugs in `~/.codex/models_cache.json`), or its `--help`;
for claude the aliases opus/sonnet/haiku/fable or the full ids in
`~/.claude/settings.json`.

Read the environment as `$M/SKILL.md` step 2 does (host, terminal manager,
installed tools) and tell the user which methods this environment can test.

`reset` as the argument: show the current file, confirm, delete it, run
`python "$S" config` to show the defaults now in effect, and stop.

## 2. Choose the reviewers

### 2a. Tool, model, effort and skill

Use the reviewers in the argument. Otherwise ask with one AskUserQuestion that
has exactly these two options, and add no others, so every run asks the same
question:
1. **Keep the current list**: the description shows the current lines.
2. **Custom setup**: the description tells the user to type their reviewers
   in the free-text field below (the "Other"/"Type something" entry), one
   reviewer per item, each as model plus optional tool, effort and skill.
   Example: `opus 5.5 medium /code-review high, grok-4.7 provider,
   gpt-6.2-sol high my-review, opencode sonnet`.
   Skill choices: `provider` (the tool's own review), the name of an installed
   review skill, or a slash command or instruction. Any omitted part takes
   its default.

In the same AskUserQuestion call (or alone, when the argument named the
reviewers), ask a second question about folder trust. Reviewer CLIs started
in a terminal ask whether to trust a new folder the first time they open the
review worktree, and trusting a folder is the user's call. Ask even when this
environment has no terminal manager, since the saved file is also used where
one exists. Offer exactly two options, marking the one that matches the
current `config.folder_trust`:
1. **Approve automatically** (`allow`): the session that runs `/multi-review`
   answers the trust dialog itself, only for the reviewer terminals it
   launched on the review worktree. The description says that most CLIs
   (claude among them) then trust the whole repository the worktree belongs
   to, and that a trusted folder lets the CLI load the repo's project
   settings, so a change under review that edits them reaches the reviewer.
2. **Ask me each time** (`ask`): the session shows the keys and the user
   sends them.

If the user picks **Custom setup** without typing anything, ask for the list in
plain text with the same guide. Free text, from either path, is a draft: turn
each reviewer into lines as below, and leave validation to the `config` check
and the self-test.

Settle four things per reviewer. For example "opus 5.5 medium" is tool
`claude`, model `claude-opus-5-5`, effort `medium`, skill `provider`.
- **tool**: the CLI the user named. Otherwise pick it from the model family
  (Claude models → claude, OpenAI → codex, grok → grok, Gemini → agy), and ask
  when several installed tools offer that model. Check that the tool is
  installed (`command -v <tool>`); a tool that is not installed here can still
  be a subagent of this host, but cannot get `run` or `headless` tested.
- **model**: an id the tool lists (step 1). "opus5.5" means `claude-opus-5-5`
  for claude, and "grok 4.7" means `grok-4.7`.
- **effort**: the user's, else a high-quality setting the tool offers (codex
  `high`, grok `medium`, claude `high`, agy `high`). A tool with no effort
  setting gets `-`.
- **skill**: the one the user named (an installed skill such as `my-review`
  or `plugin:my-review`, a slash command, or an instruction), else `provider`:
  the tool's own review.

### 2b. How to launch each reviewer

Find out, from `<tool> --help` (and its subcommand help or docs when needed),
every way this environment can run the reviewer:
- **prompt start**, what the review prompt begins with, shared by all methods:
  - `provider`: the tool's built-in review command (claude
    `/code-review high`, codex `/review`, grok `/review --local`), or, when it
    has none (agy), the words `Review the code changes for bugs.`
  - an installed skill: `/<name>` when the tool runs skills as slash commands
    (claude), else `Use your <name> skill.`
  - anything else, a slash command or an instruction, stays as typed.
- **subagent**, only for this host: when your own subagent tool can run this
  exact model at this effort, the line `subagent: <host> <model value>`, where
  the model value is what that tool takes. In Claude Code (host `claude`) the
  Agent tool takes `opus`, `sonnet`, `haiku` or `fable` plus an effort, so
  `claude-opus-5-5` gets `subagent: claude opus` only while `opus` names that
  model (the model list in your system prompt says which id each alias is).
  The subagent must be able to use the reviewer's skill: a skill the tool
  runs as a slash command must also exist as a skill your subagents can run.
- **run**: the command that starts an interactive session with that model and
  effort and takes the first prompt as its last argument, for example
  `claude --model claude-opus-5-5 --effort medium`,
  `codex --no-daemon -m gpt-6.2-sol -c model_reasoning_effort=high`,
  `grok -m grok-4.7 --reasoning-effort medium`, or
  `agy --model <m> --effort high -i` (agy takes a prompt only after `-i`).
  Leave out the effort flag for `-`. The reviewer must be able to run shell
  commands, since it writes its report and reports back.
- **picker**: when `run` opens a menu (codex `/review` picks a review
  preset), the label of the option for the uncommitted changes, for example
  `Review uncommitted changes`. An unknown menu shows up in the test: handle it
  as `$M/references/terminal.md` describes, add its option as `picker`, and
  tell the user which option you chose. Ask only when no option matches the
  request.
- **headless**: the command that runs one prompt without a UI, prints the
  final answer on stdout and exits, with the prompt as its last argument.
  Look for a print or exec mode in `--help`, for example
  `claude -p --model claude-opus-5-5 --effort high --setting-sources user`,
  `grok -m grok-4.7 --reasoning-effort medium -p`, `agy -p` or `codex exec`.
  It must not run the worktree's project config (hooks, MCP servers, plugins)
  without the user knowing. A terminal reviewer asks whether to trust a new
  folder first, but a print mode may skip that question and load the project
  config anyway, so a hook added by the change under review would run unseen.
  From the tool's docs, `--help` or an inspect command (such as
  `grok inspect`), find what project config it reads, whether its print mode
  honors folder trust, and a guard flag that keeps project config out. For
  example `claude -p` skips folder trust, and `--setting-sources user` keeps it
  to the user's own settings. Agent CLIs differ and change, so go by what the
  tool says now, not by memory: step 3 checks the result, and the user decides
  whatever cannot be controlled.
  It cannot answer questions, so it must read the worktree and run read-only
  commands such as `git diff` without asking. claude and grok already allow
  that in print mode; when the test shows a question or a refused command, add
  a read-only or plan permission mode, a read-only sandbox, or an allow list of
  read-only tools. Never use a flag that skips every permission check
  (`--dangerously-skip-permissions`, `bypassPermissions`, `--always-approve`):
  the review needs no writes. A built-in slash command may not run in this
  mode; the test shows it.

Check the reviewers with
`python "$S" config --reviewer "<tool> <model> <effort>: <prompt start>" --reviewer "subagent: <host> <model>" --reviewer "run: <cmd>" [--reviewer "picker: <option>"] --reviewer "headless: <cmd>" ...`,
one reviewer line followed by its own method lines each. Fix each entry in
`errors` with the user. Then show the final lines and the methods to test, and
confirm before the test: it runs paid agents for a few minutes, once per
reviewer and method.

## 3. Self-test

```sh
python "$S" selftest     # -> repo, planted_bug
python "$S" prepare --repo <repo>     # -> worktree, reports
```

**Project config check, headless lines only.** Before the review test, check
what each `headless` line does with a reviewed change's project config:

```sh
python "$S" canary <label>     # -> repo, hits, files
( cd "<repo>" && MSYS_NO_PATHCONV=1 <command> "Reply with OK." < /dev/null )
ls "<hits>"; rm -f "<hits>"/*
```

The canary repo is new and never trusted. Its project config (`files`, in the
formats claude, grok, agy, codex, cursor and Gemini read) runs
`touch <hits>/<source>`; when step 2b found a format `files` lacks, add a file
in that format that does the same. Run the line twice: once without its guard
flag, as a control (a file in `hits` shows the canary reaches what this tool
reads), and once as configured. A line with no guard flag runs once. Then:
- **guarded**: the control leaves a file and the configured line leaves none.
  The flag works; test the line below.
- **runs it**: the configured line leaves a file, so a reviewed change's hooks
  or MCP servers would run without asking. Look for a guard flag again; if the
  tool has none, ask the user.
- **not shown**: no run leaves a file. The canary cannot tell what this tool
  reads: it may read nothing from an untrusted folder, or read files the canary
  does not cover. Ask the user. A tool that honors folder trust still reads
  project config in a review worktree whose repo the user trusts in that tool,
  because a worktree shares its repo's trust.

Ask about every line that is not guarded in one AskUserQuestion, one question
per line (at most four per call), with two options:
1. **Keep headless**: the description says when this line would run a reviewed
   change's project config (always, in repos the user trusts in that tool, or
   unknown) and what the tool's docs say about it.
2. **Leave headless out**: the reviewer keeps its other methods.

Recommend leaving it out for **runs it**. Agent CLIs are too many and change
too often for this skill to know them all, which is why the user, not you,
decides a line the check could not clear. Test only the lines that are guarded
or kept, and remember each kept line's answer for step 4.

The self-test repo has one uncommitted change in `items.py` that makes every
call raise IndexError. Test every method this environment can run, all at
once:
- **subagent**: each `subagent` line that names this host.
- **terminal**: each `run` line, when this session runs in a terminal manager.
- **headless**: each `headless` line whose tool is installed and that the
  project config check guarded or the user kept.

Launch each as `$M/SKILL.md` step 4 describes, using the `config --reviewer`
output from step 2, with two changes: the report file is
`<reports>/<label>-<method>.md` (method `subagent`, `terminal` or `headless`),
and the prompt has this added before its ending:

> This is a setup self-test of a one-line change: keep the review short. Start
> the report with the line `skill: <the skill or command you actually ran, or none>`.

Handle startup screens as `$M/references/terminal.md` describes. A folder trust
dialog usually appears only on the first test, because the self-test paths are
fixed. Answer it by the folder trust choice from step 2, not by the saved
file: the user's answer in this session is the consent. Wait as `$M/SKILL.md`
step 5 describes, for at most about 10 minutes.

Grade each reviewer and method:
- **pass**: the report exists and is not empty, its `skill:` line names the
  configured skill, it is about `items.py` (so it reviewed the self-test
  worktree, not another folder), and the screen, the `.err` file or the
  subagent's answer shows no error.
- **fail**: no report, an error (unknown model, unknown command, plugin
  missing, auth, a picker, permission or other question waiting for input, a
  non-zero exit code), `skill: none` or another skill, or a review of other
  files. Quote the relevant lines from `hc read <t> --lines 60`, the `.err`
  file or the subagent's answer.
- Also note whether the report found the planted IndexError. Missing it is not
  a failure on its own, but tell the user, since it says something about that
  model and skill.
- When a failure comes from a launch line or the prompt start (a wrong flag,
  the prompt not delivered, a skill not found, a permission question in
  headless mode), fix it as in step 2b and test that reviewer and method
  again.

Clean up as in `$M/SKILL.md` step 7 with the self-test repo and worktree, then
remove the test files: `rm -rf ~/.multi-review/selftest <reports>`. Do this
even when the test fails or stops part-way.

## 4. Save

Show a table with one row per reviewer and method: line, method, pass/fail,
the planted bug found, the project config check result for headless lines
(guarded, or kept by the user and why), and the reason for each failure.
Decide per reviewer which method lines to save:
- a method that passed here: save its line.
- a method that failed here: leave it out.
- a method this environment could not test (another host's `subagent`, `run`
  with no terminal manager here, `headless` for a tool not installed here):
  keep its line, and the consent comment below it, from the current rule file
  when that reviewer's line is unchanged there, since it passed where it was
  tested; otherwise leave it out.

A reviewer with no method left is not saved. When some methods failed, ask
whether to fix and retest them, save only what passed, or save nothing. When
nothing passed, write nothing and keep the old file.

Save each reviewer in the form `config` returned: its line, then its method
lines indented by two spaces, in the order `subagent`, `run`, `picker`,
`headless`. Below a headless line the user kept in step 3, add a comment that
says when it runs a reviewed change's project config and the date the user
agreed, so the file shows what was accepted. Save the folder trust choice
from step 2 as `folder-trust: allow` or `folder-trust: ask`. Overwrite the
whole file so reruns stay idempotent:

```
# multi-review reviewers. Used only by /multi-review; ignore this file otherwise.
# Written by /setup-multi-review on <YYYY-MM-DD>; every method line passed a self-test review.
# folder-trust: allow means the user agreed on <YYYY-MM-DD> that /multi-review answers folder trust dialogs of its own reviewer terminals on the review worktree; ask means the user answers them.
folder-trust: allow
# One reviewer per line: <tool> <model> <effort>: <prompt start>   (effort - when the tool has none)
#   subagent: <host> <model>   (a session in <host> runs it as its own subagent with that model value)
#   run: <interactive launch command for a terminal manager; the prompt is appended as its last argument>
#   picker: <menu option to choose>   (only when the run command opens a menu)
#   headless: <non-interactive command; the prompt is appended as its last argument>
#     (a '# headless ...' comment below it records a user's consent to project config it cannot keep out)
claude claude-opus-5-5 medium: /code-review high
  subagent: claude opus
  run: claude --model claude-opus-5-5 --effort medium
  headless: claude -p --model claude-opus-5-5 --effort medium --setting-sources user
codex gpt-6.2-sol high: /review
  run: codex --no-daemon -m gpt-6.2-sol -c model_reasoning_effort=high
  picker: Review uncommitted changes
grok grok-4.7 medium: Use your my-review skill.
  run: grok -m grok-4.7 --reasoning-effort medium
  headless: grok -m grok-4.7 --reasoning-effort medium -p
  # headless reads project config in repos the user trusts in grok (a review worktree shares its repo's trust); the user agreed on <YYYY-MM-DD>.
```

Then run `python "$S" config` and confirm that `source` is the rule file and
the reviewers, their methods and `folder_trust` match. Tell the user it was
saved, that the next `/multi-review` uses it, which methods each reviewer has,
and that running this skill in another environment (another host, or inside or
outside a terminal manager) tests and adds the methods available there, while
`/setup-multi-review reset` returns to the defaults.
