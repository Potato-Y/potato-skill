# Terminal method

How to run reviewers in the terminal or agent manager the session runs in.
Each reviewer gets its own terminal running its `run` command, in the review
worktree. herdr is described in full; for another manager, map the same steps
(see the end).

## herdr

Needs herdr-core's `hc` CLI. Read the manual that ships with the installed
`hc`, once per session before the first `hc` command: `hc --skill`. It is
version-matched, so no separate herdr skill is needed.

### Launch

One `hc run --bg` per reviewer, all with `--cwd <worktree>`. Prefix the
commands with `MSYS_NO_PATHCONV=1`: without it Git Bash rewrites an argument
like `/review` into `C:/Program Files/Git/review`. `$HC_TERMINAL_ID` expands in
your shell to your own address, which is where reports should go.

On Linux and macOS, start `<run>` with `env PATH="$PATH"`. The hc core may run
with a bare system PATH that lacks the user's install folders (for example
`~/.local/bin`), so the CLI fails to start (`spawn_failed`) or the reviewer
cannot find `hc` to report. Windows terminals already load the user's PATH, so
leave it out there.

The prompt's `<ending>` writes the report and reports back. It says that the
report back is allowed: grok's own auto-review otherwise reads the prompt's
"do not ... post" as forbidding `hc send` and blocks it.

```sh
P="<skill_line> Scope: ... what you did not check. Write the report to <reports>/<label>.md. Then report back with this command, which the read-only rule allows: hc send $HC_TERMINAL_ID \"done <reports>/<label>.md\""

MSYS_NO_PATHCONV=1 hc run --bg --name <terminal> --cwd "$WT" env PATH="$PATH" <run> "$P"
```

For example `<run>` is `codex --no-daemon -m gpt-6.2-sol -c model_reasoning_effort=high`.
Put `MSYS_NO_PATHCONV=1` on the `hc` command only, never `export` it: it also
stops Git Bash from translating `$HOME` paths for `python`.

Only the first prompt of `hc run` and keys typed with `hc keys` arrive as
typed. `hc send` wraps text in `<hc from=...>` tags, so a slash command sent
that way arrives as plain text and does not run.

### A command that opens a menu

When the entry has `picker`, or the screen shows a menu waiting for input,
launch without the prompt
(`hc run --bg --name <terminal> --cwd "$WT" env PATH="$PATH" <run>`) and handle
startup screens until the prompt is idle. Type the command one key per
character, for example `MSYS_NO_PATHCONV=1 hc keys <t> / r e v i e w enter`
(`hc keys --help` names other keys, such as the one for a space). Read the menu
(`hc read <t> --lines 0`), find the option whose label matches the request
(`picker` names it; with no `picker`, the option for the uncommitted changes,
since that is the review target), move to it with `down`/`up` from the `›`
marker, press `enter`, and read again to confirm the review started. Menus
change between CLI versions, so go by the label, never by a remembered
position. When that review finishes (`hc wait <t>`), send the rest of `$P`
with `hc send`: from "Scope:" on, asking it to write its review to the report
file and send `done`. Only ask the user when no option matches the request.

### Startup screens

Check each launch after about 20 seconds (`hc get <t>`, `hc read <t> --lines 0`)
and handle startup screens:
- **Folder trust dialog** (any CLI): trusting a folder is the user's call, so
  check `folder_trust` from `config`. Answer the dialog only for a reviewer
  terminal you launched in this run, and only when its screen names the review
  worktree or the repo root it belongs to:
  - `allow`: the user agreed in `/setup-multi-review` that you answer it
    yourself. Read the dialog and choose its trust option by the label on
    screen, for example `hc keys <t> down enter` (claude), `hc keys <t> y`
    (grok) or `hc keys <t> enter` (codex, agy); other tools differ. Read again
    to confirm it moved on. If the permission system refuses the command, fall
    back to `ask`.
  - `ask`: show the user the exact keys to send themselves, for example
    `! hc keys <t> down enter`, continue after they confirm, and mention once
    that `/setup-multi-review` can save consent so you answer it yourself.

  Trust sticks to the repo root (claude, codex, grok) or the fixed worktree
  path (agy), so this is usually a one-time step per repo. Claude's dialog says
  so: trusting the worktree trusts the whole repository it belongs to,
  including anything added there later.
- **Codex "Hooks need review"** (after trusting a folder): `hc keys <t> esc`
  continues without trusting the hooks. Trusting them is the user's call.
- **Codex update notice**: `hc keys <t> esc` skips it.
- **Launch task not delivered** (`first_message.sent: false`): read the
  screen first, since it may still have arrived. A prompt that starts with
  plain words can be sent with `hc send` once the prompt is idle. A prompt that
  starts with a slash command cannot (see above): kill the terminal and launch
  it again.

### Wait

```sh
hc wait --children all --timeout 590
```

Repeat until every terminal reviewer is done. A `reason: message` return means
a `done <path>` report arrived; wait again for the rest. When a reviewer is
`blocked`, read its screen. Grok's own auto-review sometimes blocks the final
`hc send` and asks for approval, and the report file may not be on disk until
that request is answered. Decline it (the report is what you need, and
approving a reviewer's request is the user's call), then check the report
file. If the report file exists, the review is finished. If a reviewer wrote
no file, take its final answer from `hc read <t> --lines 150` and save it as
the report.

### Close

```sh
for t in <terminal> ...; do hc kill $t; hc rm $t; done   # every terminal reviewer's `terminal`
```

Confirm no `mr-*` terminal is left.

## Another manager

Read its manual first (`<cli> --help`, its docs, or a skill it ships). You need
the same operations herdr gives:

| Step | herdr | You need |
|---|---|---|
| launch | `hc run --bg --name <t> --cwd "$WT" <run> "$P"` | a new terminal in the worktree running `<run>` with the prompt as its last argument, named after `terminal` |
| read | `hc read <t> --lines 0` | the terminal's current screen |
| type | `hc keys <t> ...` | keys typed into it, for startup screens and menus |
| wait | `hc wait`, `hc send` from the reviewer | a way to know it finished |
| close | `hc kill <t>; hc rm <t>` | closing the terminal |

Everything above that is not an `hc` command still applies: the PATH caveat
when the manager starts processes with a bare PATH, menus, startup screens and
folder trust (send the manager's equivalent keys), the report file and the
cleanup. When the manager has no way for a reviewer to message you, end the
prompt at "Write the report to <reports>/<label>.md." and treat a non-empty
report file, together with an idle screen, as done: check about once a minute.
If the manager cannot launch, read or type into a terminal from your shell,
treat it as no terminal manager and fall back to headless (SKILL.md step 2).
