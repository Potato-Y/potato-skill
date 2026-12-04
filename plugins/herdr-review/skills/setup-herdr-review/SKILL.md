---
name: setup-herdr-review
description: Configure which reviewers /herdr-review runs, each as any tool, model and effort plus how to launch it and make it review (for example claude opus with /code-review, grok with its own /review, or another CLI with an installed review skill), prove each choice works with a short real hc review of a planted bug, and save only what passed. Use for /setup-herdr-review, "configure herdr-review", "change the herdr-review reviewers/models/skills", or resetting herdr-review to its defaults.
argument-hint: "[reviewers: e.g. 'opus 5.5 medium /code-review, grok provider, opencode sonnet'] | reset"
---

# Setup herdr-review

Writes `~/.claude/rules/herdr-review.md`: one reviewer per line, in the form
`<tool> <model> <effort>: <prompt start>`, each followed by an indented
`run: <launch command>` line (and `picker: <option>` when its command opens a
menu), plus a `folder-trust` line with the user's consent for folder trust
dialogs. The tool can be any CLI agent that runs in a terminal, not only
claude, codex, grok or agy. `/herdr-review` reads it through its script,
so a change applies to the next run. Claude Code also loads it into new
sessions, which is why the file says it is only for `/herdr-review`.

A reviewer is saved only after that exact launch command and prompt start
finished a real review in an hc terminal. The point is that `/herdr-review`
never finds out mid-review that a model id or flag is wrong, a skill is not
installed, or a slash command opens a picker.

This skill ships together with `herdr-review`, which sits beside it:
`H="<this skill's base directory>/../herdr-review"`. If `$H/SKILL.md` is
missing, tell the user to install herdr-review next to this skill and stop.
`S="$H/scripts/herdr_review.py"`, and every subcommand prints JSON. Follow the
`hc` check and manual loading at the top of `$H/SKILL.md` (no separate herdr
skill is needed). Launch, wait and cleanup follow its sections 3, 4 and 6.
Read those sections before the test.

## 1. Current state

Run `python "$S" config` and `python "$S" detect`. `config.source` is the rule
file when one exists, else `defaults`. Show the user the current reviewer list
in the file format. Available models come from each tool itself, never a
guess: `detect`, a models subcommand or flag (`grok models`, `agy models`, ...),
a model cache (the slugs in `~/.codex/models_cache.json`), or its `--help`;
for claude the aliases opus/sonnet/haiku/fable or the full ids in
`~/.claude/settings.json`.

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
reviewers), ask a second question about folder trust. Reviewer CLIs ask
whether to trust a new folder the first time they open the review worktree,
and trusting a folder is the user's call. Offer exactly two options, marking
the one that matches the current `config.folder_trust`:
1. **Approve automatically** (`allow`): the session that runs `/herdr-review`
   answers the trust dialog itself, only for the reviewer terminals it
   launched on the review worktree. The description says that most CLIs
   (claude among them) then trust the whole repository the worktree belongs
   to, and that a trusted folder lets the CLI load the repo's project
   settings, so a change under review that edits them reaches the reviewer.
2. **Ask me each time** (`ask`): the session shows the keys and the user
   sends them.

If the user picks **Custom setup** without typing anything, ask for the list in plain
text with the same guide. Free text, from either path, is a draft: turn each
reviewer into a line as below, and leave validation to the `config` check and
the self-test.

Settle four things per reviewer. For example "opus 5.5 medium" is tool
`claude`, model `claude-opus-5-5`, effort `medium`, skill `provider`.
- **tool**: the CLI the user named. Otherwise pick it from the model family
  (Claude models → claude, OpenAI → codex, grok → grok, Gemini → agy), and ask
  when several installed tools offer that model. Check that the tool is
  installed (`command -v <tool>`).
- **model**: an id the tool lists (step 1). "opus5.5" means `claude-opus-5-5`
  for claude, and "grok 4.7" means `grok-4.7`.
- **effort**: the user's, else a high-quality setting the tool offers (codex
  `high`, grok `medium`, claude `high`, agy `high`). A tool with no effort
  setting gets `-`.
- **skill**: the one the user named (an installed skill such as `my-review`
  or `plugin:my-review`, a slash command, or an instruction), else `provider`:
  the tool's own review.

### 2b. How to use each tool

Find out, from `<tool> --help` (and its subcommand help or docs when needed),
how this tool runs a review in an hc terminal:
- **run**: the command that starts an interactive session with that model and
  effort and takes the first prompt as its last argument, for example
  `claude --model claude-opus-5-5 --effort medium`,
  `codex --no-daemon -m gpt-6.2-sol -c model_reasoning_effort=high`,
  `grok -m grok-4.7 --reasoning-effort medium`, or
  `agy --model <m> --effort high -i` (agy takes a prompt only after `-i`).
  Leave out the effort flag for `-`. The reviewer must be able to run shell
  commands, since it writes its report and runs `hc send`.
- **prompt start**, what the review prompt begins with:
  - `provider`: the tool's built-in review command (claude
    `/code-review high`, codex `/review`, grok `/review --local`), or, when it
    has none (agy), the words `Review the code changes for bugs.`
  - an installed skill: `/<name>` when the tool runs skills as slash commands
    (claude), else `Use your <name> skill.`
  - anything else, a slash command or an instruction, stays as typed.
- **picker**: when the command opens a menu (codex `/review` picks a review
  preset), the label of the option for the uncommitted changes, for example
  `Review uncommitted changes`. You operate the menu through hc as
  `$H/SKILL.md` section 3 describes. An unknown menu shows up in the test:
  handle it the same way, add its option as `picker`, and tell the user which
  option you chose. Ask only when no option matches the request.

Check the reviewers with
`python "$S" config --reviewer "<tool> <model> <effort>: <prompt start>" --reviewer "run: <cmd>" [--reviewer "picker: <option>"] ...`,
one reviewer line followed by its own `run:` line each. Fix each entry in
`errors` with the user. Then show the final lines and confirm before the test,
because the test runs paid agents for a few minutes.

## 3. Self-test

```sh
python "$S" selftest     # -> repo, planted_bug
python "$S" prepare --repo <repo>     # -> worktree, reports
```

The self-test repo has one uncommitted change in `items.py` that makes every
call raise IndexError. Launch every reviewer at once as in herdr-review
section 3, using the `config --reviewer` output from step 2 and its prompt
with this added at the end:

> This is a setup self-test of a one-line change: keep the review short. Start
> the report with the line `skill: <the skill or command you actually ran, or none>`.

Handle startup screens the way section 3 describes. A folder trust dialog
usually appears only on the first test, because the self-test paths are fixed.
Answer it by the folder trust choice from step 2, not by the saved file: the
user's answer in this session is the consent.
Wait as in section 4, for at most two `hc wait` rounds (about 10 minutes).

Grade each reviewer:
- **pass**: `<reports>/<label>.md` exists and is not empty, its `skill:` line
  names the configured skill, and the screen shows no error.
- **fail**: no report, or an error on screen (unknown model, unknown command,
  plugin missing, auth, a picker or prompt waiting for input), or `skill: none`
  or another skill. Quote the relevant lines from `hc read <t> --lines 60`.
- Also note whether the report found the planted IndexError. Missing it is not
  a failure on its own, but tell the user, since it says something about that
  model and skill.
- When a failure comes from the `run` command or the prompt start (a wrong
  flag, the prompt not delivered, a skill not found), fix it as in step 2b and
  test that reviewer again.

Clean up as in section 6 with the self-test repo and worktree, then remove
the test files: `rm -rf ~/.herdr-review/selftest <reports>`. Do this even when
the test fails or stops part-way.

## 4. Save

Show a table with one row per reviewer: line, pass/fail, the planted bug found,
and the reason for each failure. Write only lines that passed:
- all passed: write them.
- some failed: ask whether to fix and retest the failed ones, save only the
  passing ones, or save nothing.
- none passed: write nothing, and keep the old file.

Save each reviewer in the form `config` returned: its line, then its `run:`
and `picker:` lines indented by two spaces. Save the folder trust choice from
step 2 as `folder-trust: allow` or `folder-trust: ask`. Overwrite the whole file so reruns stay idempotent:

```
# herdr-review reviewers. Used only by /herdr-review; ignore this file otherwise.
# Written by /setup-herdr-review on <YYYY-MM-DD>; every reviewer passed a self-test review.
# folder-trust: allow means the user agreed on <YYYY-MM-DD> that /herdr-review answers folder trust dialogs of its own reviewer terminals on the review worktree; ask means the user answers them.
folder-trust: allow
# One reviewer per line: <tool> <model> <effort>: <prompt start>   (effort - when the tool has none)
#   run: <launch command; the prompt is appended as its last argument>
#   picker: <menu option to choose>   (only when the command opens a menu)
claude claude-opus-5-5 medium: /code-review high
  run: claude --model claude-opus-5-5 --effort medium
codex gpt-6.2-sol high: /review
  run: codex --no-daemon -m gpt-6.2-sol -c model_reasoning_effort=high
  picker: Review uncommitted changes
grok grok-4.7 medium: Use your my-review skill.
  run: grok -m grok-4.7 --reasoning-effort medium
```

Then run `python "$S" config` and confirm that `source` is the rule file and
the reviewers and `folder_trust` match. Tell the user it was saved, that the next
`/herdr-review` uses it, and that rerunning this skill changes it or
`/setup-herdr-review reset` returns to the defaults.
