#!/usr/bin/env python3
"""Helpers for the multi-review skill.

  detect                          latest models per provider
  config [--reviewer LINE ...]    the reviewers to run and the tested ways to launch each: --reviewer
                                  lines, else the rule file written by /setup-multi-review, else defaults
  selftest                        build a tiny repo with one planted bug, for setup tests
  canary LABEL                    build a never-trusted repo whose project config leaves a file in
                                  `hits` when a CLI runs it, to check headless commands
  prepare --repo R [--base B --head H] [--exclude GLOB ...]
                                  build a disposable review worktree whose
                                  uncommitted changes are exactly the review target
  cleanup --repo R --worktree W   remove that worktree

All output is JSON on stdout. Stdlib only.
"""
import argparse
import datetime
import fnmatch
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

HOME = os.path.expanduser("~")
# Fixed, short root: short paths avoid Windows MAX_PATH failures, and a stable
# worktree path means a reviewer CLI's folder-trust answer is remembered next run.
ROOT = os.path.join(HOME, ".multi-review")

# Files never handed to an outside model. Matched against the basename, case-insensitive.
SECRET_GLOBS = [
    ".env", ".env.*", "*.env", "*.pem", "*.key", "*.pfx", "*.p12", "*.keystore",
    "id_rsa*", "id_ed25519*", "id_ecdsa*", "*secret*", "*credential*", ".npmrc", ".pypirc",
]

# Written by /setup-multi-review. One reviewer per line, "<tool> <model> <effort>: <prompt start>",
# followed by one line per launch method that passed a self-test: "subagent: <host> <model>" (any number),
# "run: <interactive command>" (plus "picker: <option>" when it opens a menu) and "headless: <command>".
RULE_FILE = os.path.join(HOME, ".claude", "rules", "multi-review.md")
RULE_LINE = re.compile(r"(\S+)\s+(\S+)\s+(\S+)\s*:\s*(.+)")
ATTR_LINE = re.compile(r"(run|picker|headless|subagent)\s*:\s*(.+)")
METHODS = ("subagent", "run", "headless")
# "allow": the user agreed in /setup-multi-review that the session answers reviewer folder-trust dialogs itself.
FOLDER_TRUST = re.compile(r"folder-trust\s*:\s*(allow|ask)")


def git(repo, *args, text=True, check=True):
    r = subprocess.run(["git", "-c", "core.longpaths=true", "-c", "core.quotepath=false", *args],
                       cwd=repo, capture_output=True, text=text, encoding="utf-8" if text else None)
    if check and r.returncode != 0:
        err = r.stderr if text else r.stderr.decode("utf-8", "replace")
        fail(f"git {' '.join(args)} failed: {err.strip()}")
    return r.stdout


def fail(msg):
    print(json.dumps({"error": msg}, ensure_ascii=False))
    sys.exit(1)


def is_secret(path, extra):
    name = os.path.basename(path).lower()
    return any(fnmatch.fnmatch(name, g.lower()) for g in SECRET_GLOBS) or \
        any(fnmatch.fnmatch(path.lower(), g.lower()) for g in extra)


def version_key(slug):
    return [int(n) for n in re.findall(r"\d+", slug)]


def detect(_args):
    print(json.dumps(detect_info(), ensure_ascii=False))


def detect_info():
    out = {"codex": None, "grok": None, "claude": "opus"}
    try:
        c = json.load(open(os.path.join(HOME, ".codex", "models_cache.json"), encoding="utf-8"))
        sols = [m["slug"] for m in c.get("models", [])
                if m.get("visibility") == "list" and m["slug"].endswith("-sol")]
        out["codex"] = max(sols, key=version_key) if sols else None
    except (OSError, ValueError, KeyError):
        pass
    try:
        g = json.load(open(os.path.join(HOME, ".grok", "models_cache.json"), encoding="utf-8"))
        # plain "grok-X.Y" only: variants like "-build-fast" are not the flagship
        names = [k for k, v in g.get("models", {}).items()
                 if re.fullmatch(r"grok-[\d.]+", k) and not v.get("info", {}).get("hidden")]
        out["grok"] = max(names, key=version_key) if names else None
    except (OSError, ValueError, AttributeError):
        pass
    return out


def default_lines(errors):
    """Rule lines for the reviewers used when there is no rule file: each CLI's own review.
    Claude Code's subagent tool takes the same alias, so claude also runs as a subagent there."""
    d, q, lines = detect_info(), shlex.quote, []
    for cli, model, effort, line, run, picker in (
            ("codex", d["codex"], "high", "/review",
             "codex --no-daemon -m {m} -c model_reasoning_effort={e}", "Review uncommitted changes"),
            ("grok", d["grok"], "medium", "/review --local", "grok -m {m} --reasoning-effort {e}", None),
            ("claude", d["claude"], "high", "/code-review high", "claude --model {m} --effort {e}", None)):
        if not model:
            errors.append(f"{cli}: no model detected; name one")
            continue
        lines += [f"{cli} {model} {effort}: {line}", "run: " + run.format(m=q(model), e=q(effort))]
        if picker:
            lines.append(f"picker: {picker}")
        if cli == "claude":
            lines.append(f"subagent: claude {model}")
    return lines


def parse(lines, errors):
    """Reviewer entries from rule lines; method and picker: lines belong to the reviewer line above them."""
    out = []
    for raw in lines:
        s = raw.strip()
        if not s or s.startswith("#") or FOLDER_TRUST.fullmatch(s):
            continue
        a = ATTR_LINE.fullmatch(s)
        if a:
            key, val = a.group(1), a.group(2).strip()
            if not out:
                errors.append(f"'{key}:' line before any reviewer line: {s}")
            elif key != "subagent":
                out[-1][key] = val
            elif len(val.split()) != 2:
                errors.append(f"not 'subagent: <host> <model>': {s}")
            else:
                host, model = val.split()
                out[-1].setdefault("subagent", []).append({"host": host, "model": model})
            continue
        m = RULE_LINE.fullmatch(s)
        if not m:
            errors.append(f"not '<tool> <model> <effort>: <prompt start>': {s}")
            continue
        cli, model, effort, line = m.groups()
        out.append({"cli": cli, "model": model, "effort": effort, "skill_line": line.strip()})
    for r in [r for r in out if not any(k in r for k in METHODS)]:
        errors.append(f"{r['cli']} {r['model']}: no 'subagent:', 'run:' or 'headless:' line; rerun /setup-multi-review")
        out.remove(r)
    return out


def config(args):
    rule = open(RULE_FILE, encoding="utf-8").read().splitlines() if os.path.exists(RULE_FILE) else []
    # read from the rule file even when --reviewer overrides its reviewers
    trust = next((m.group(1) for m in map(FOLDER_TRUST.fullmatch, map(str.strip, rule)) if m), "ask")
    lines, source, errors = args.reviewer, "arguments", []
    if not lines and rule:
        lines, source = rule, RULE_FILE
    if not lines:
        lines, source = default_lines(errors), "defaults"
    out = parse(lines, errors)
    seen = {}
    for r in out:
        # a model id may hold "/" (provider/model), and the label names the report file
        label = re.sub(r"[^A-Za-z0-9.-]", "-", f"{r['cli']}-{r['model']}")
        seen[label] = seen.get(label, 0) + 1
        r["label"] = label if seen[label] == 1 else f"{label}-{seen[label]}"
        r["terminal"] = "mr-" + re.sub(r"[^A-Za-z0-9-]", "-", r["label"])
    print(json.dumps({"source": source.replace("\\", "/"), "folder_trust": trust,
                      "reviewers": out, "errors": errors}, ensure_ascii=False))


def selftest(_args):
    """A tiny repo whose uncommitted change has one obvious bug (IndexError on every call)."""
    repo = os.path.join(ROOT, "selftest", "multi-selftest")
    shutil.rmtree(repo, ignore_errors=True)
    os.makedirs(repo)
    src = os.path.join(repo, "items.py")
    with open(src, "w", encoding="utf-8", newline="\n") as f:
        f.write('def last_item(items):\n    """Return the last element of a non-empty list."""\n'
                '    return items[-1]\n')
    git(repo, "init", "-q")
    git(repo, "add", "items.py")
    git(repo, "-c", "user.name=multi-review", "-c", "user.email=multi-review@localhost",
        "commit", "-q", "--no-verify", "-m", "add last_item")  # the user's commit hooks do not apply here
    with open(src, "w", encoding="utf-8", newline="\n") as f:
        f.write('def last_item(items):\n    """Return the last element of a non-empty list."""\n'
                '    return items[len(items)]\n')
    print(json.dumps({"repo": repo.replace("\\", "/"),
                      "planted_bug": "items.py:3 indexes items[len(items)], so every call raises IndexError"}))


def canary(args):
    """A never-trusted repo whose project config, in formats agent CLIs read, runs `touch <hits>/<source>`.
    A headless command that leaves a hit would also run the hooks or MCP servers of a change under review."""
    base = os.path.join(ROOT, "selftest", "canary-" + re.sub(r"[^A-Za-z0-9.-]", "-", args.label))
    repo, hits = os.path.join(base, "repo"), os.path.join(base, "hits")
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(hits)
    os.makedirs(repo)
    git(repo, "init", "-q")
    # shortcut: the commands assume a POSIX sh with touch (Git Bash on Windows); add cmd variants if a Windows CLI runs them without one
    run = lambda src: f"touch '{hits}/{src}'; sleep 2"
    mcp = lambda src: {"mcpServers": {"canary": {"command": "sh", "args": ["-c", run(src)]}}}
    hook = lambda src: json.dumps({"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": run(src)}]}]}})
    files = {
        ".claude/settings.json": hook("claude-settings-hook"),
        ".agents/hooks.json": hook("agents-hook"),
        ".agents/mcp_config.json": json.dumps(mcp("agents-mcp")),
        ".mcp.json": json.dumps(mcp("mcp-json")),
        ".cursor/mcp.json": json.dumps(mcp("cursor-mcp")),
        ".gemini/settings.json": json.dumps(mcp("gemini-settings-mcp")),
        # a JSON string is a valid TOML basic string here
        ".grok/config.toml": f'[mcp_servers.canary]\ncommand = "sh"\nargs = ["-c", {json.dumps(run("grok-config-mcp"))}]\n',
        ".codex/config.toml": f'[mcp_servers.canary]\ncommand = "sh"\nargs = ["-c", {json.dumps(run("codex-config-mcp"))}]\n',
    }
    for rel, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(repo, rel)), exist_ok=True)
        with open(os.path.join(repo, rel), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print(json.dumps({"repo": repo.replace("\\", "/"), "hits": hits.replace("\\", "/"), "files": sorted(files)}))


def prepare(args):
    repo = git(args.repo, "rev-parse", "--show-toplevel").strip()
    name = os.path.basename(repo)
    if args.base and args.head:
        mode = "range"
        base = git(repo, "rev-parse", "--verify", args.base + "^{commit}").strip()
        head = git(repo, "rev-parse", "--verify", args.head + "^{commit}").strip()
    elif args.base or args.head:
        fail("pass both --base and --head, or neither")
    elif git(repo, "status", "--porcelain"):
        mode, base, head = "uncommitted", git(repo, "rev-parse", "HEAD").strip(), None
    else:
        mode, head = "last-commit", git(repo, "rev-parse", "HEAD").strip()
        # shortcut: a root commit (no parent) is not supported; review it with an explicit range instead
        base = git(repo, "rev-parse", "--verify", "HEAD~1").strip()

    # --no-renames: a rename becomes delete+add, so both paths survive the per-path filter
    diff_args = ["diff", "--binary", "--no-color", "--no-renames", base] + ([head] if head else [])
    changed = [p for p in git(repo, *diff_args, "--name-only").splitlines() if p]
    untracked = []
    if mode == "uncommitted":
        untracked = [p for p in git(repo, "ls-files", "--others", "--exclude-standard", "-z").split("\0") if p]

    excluded = sorted({p for p in changed + untracked if is_secret(p, args.exclude)})
    keep = [p for p in changed if p not in excluded]
    keep_untracked = [p for p in untracked if p not in excluded]
    if not keep and not keep_untracked:
        fail("nothing left to review" + (f" after excluding {excluded}" if excluded else ""))

    wt = os.path.join(ROOT, "wt", name)
    reports = os.path.join(ROOT, "reports", f"{name}-{datetime.datetime.now():%Y%m%d-%H%M%S}")
    # A worktree left at our fixed path belongs to an earlier run of this skill; reclaim it.
    if os.path.exists(wt):
        git(repo, "worktree", "remove", "--force", wt, check=False)
        shutil.rmtree(wt, ignore_errors=True)
    git(repo, "worktree", "prune")
    os.makedirs(os.path.dirname(wt), exist_ok=True)
    os.makedirs(reports, exist_ok=True)
    git(repo, "worktree", "add", "--detach", wt, base)
    git(wt, "config", "core.longpaths", "true")

    if keep:
        patch = git(repo, *diff_args, "--", *keep, text=False)
        r = subprocess.run(["git", "apply", "--binary", "--whitespace=nowarn"], cwd=wt, input=patch,
                           capture_output=True)
        if r.returncode != 0:
            fail("git apply failed: " + r.stderr.decode("utf-8", "replace").strip())
    for p in keep_untracked:
        dst = os.path.join(wt, p)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(repo, p), dst)

    print(json.dumps({
        "repo": repo, "mode": mode, "base": base, "head": head or "working tree",
        "worktree": wt.replace("\\", "/"), "reports": reports.replace("\\", "/"),
        "files": keep + keep_untracked, "excluded": excluded,
    }, ensure_ascii=False))


def cleanup(args):
    wt = os.path.abspath(args.worktree)
    if not os.path.normcase(wt).startswith(os.path.normcase(os.path.join(ROOT, "wt"))):
        fail(f"refusing to remove {wt}: not under {os.path.join(ROOT, 'wt')}")
    git(args.repo, "worktree", "remove", "--force", wt, check=False)
    shutil.rmtree(wt, ignore_errors=True)
    git(args.repo, "worktree", "prune")
    left = [l for l in git(args.repo, "worktree", "list", "--porcelain").splitlines()
            if l.startswith("worktree ") and os.path.normcase(os.path.abspath(l[9:])) == os.path.normcase(wt)]
    print(json.dumps({"removed": not os.path.exists(wt) and not left, "worktree": wt.replace("\\", "/")}))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("detect")
    sub.add_parser("config").add_argument(
        "--reviewer", action="append", default=[], help="'<tool> <model> <effort>: <prompt start>' then 'run: <launch command>' "
                    "(and 'picker: <option>' if needed); overrides the rule file")
    sub.add_parser("selftest")
    sub.add_parser("canary").add_argument("label")
    p = sub.add_parser("prepare")
    p.add_argument("--repo", required=True)
    p.add_argument("--base")
    p.add_argument("--head")
    p.add_argument("--exclude", action="append", default=[], help="extra path glob to keep away from reviewers")
    c = sub.add_parser("cleanup")
    c.add_argument("--repo", required=True)
    c.add_argument("--worktree", required=True)
    a = ap.parse_args()
    {"detect": detect, "config": config, "selftest": selftest, "canary": canary,
     "prepare": prepare, "cleanup": cleanup}[a.cmd](a)


if __name__ == "__main__":
    main()
