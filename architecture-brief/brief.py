#!/usr/bin/env python3
"""Collect source evidence for an architecture question from a committed Git snapshot."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import textwrap
from urllib.parse import quote, urlsplit


STOP_WORDS = set("a an and are as at be by can code does for from how i in is it me of on or the this to was what when where which who why with work works would".split())
IGNORED = (
    "README*", "*.md", "*.lock", "*-lock.json", "*.min.js", "**/vendor/**",
    "**/node_modules/**", "**/dist/**", "vendor/**", "dist/**",
)


def git(repo, *args, allowed=(0,)):
    result = subprocess.run(
        ["git", "-C", os.fspath(repo), *args],
        capture_output=True, encoding="utf-8", errors="replace", check=False,
    )
    if result.returncode not in allowed:
        raise ValueError(result.stderr.strip() or f"git {args[0]} failed")
    return result.stdout.strip("\n")


def search_terms(query, extra):
    words = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", query)
    return list(dict.fromkeys(
        [value.strip().lower() for value in extra if value.strip()]
        + [word.lower() for word in words if len(word) > 2 and word.lower() not in STOP_WORDS]
    ))


def github_base(remote):
    if remote.startswith("git@github.com:"):
        remote = "https://github.com/" + remote.partition(":")[2]
    url = urlsplit(remote)
    path = url.path.strip("/").removesuffix(".git")
    if url.hostname == "github.com" and re.fullmatch(r"[\w.-]+/[\w.-]+", path):
        return "https://github.com/" + path
    return None


def source_matches(repo, commit, terms, paths):
    patterns = [arg for term in terms for arg in ("-e", term)]
    exclusions = [":(exclude,glob)" + pattern for pattern in IGNORED]
    raw = git(repo, "grep", "-F", "-i", "-I", "--no-textconv", "-n", "-z",
              *patterns, commit, "--", *(paths or ["."]), *exclusions, allowed=(0, 1))
    matches = []
    for record in raw.splitlines():
        if not record:
            continue
        location, line, code = record.split("\0", 2)
        path = location.removeprefix(commit + ":")
        hits = sum(term in code.lower() for term in terms)
        declaration = bool(re.search(r"^\s*(?:async\s+)?(?:def|class|function|export|fn|func)\b", code))
        matches.append((path, int(line), code, hits, declaration))
    return sorted(matches, key=lambda row: (-row[3], -row[4], row[0], row[1]))


def select_matches(matches, limit):
    selected = []
    for row in matches:
        path, line = row[:2]
        same_file = [other for other in selected if other[0] == path]
        if len(same_file) >= 3 or any(abs(other[1] - line) <= 3 for other in same_file):
            continue
        selected.append(row)
        if len(selected) == limit:
            break
    return selected


def literal(value):
    longest = max((len(run) for run in re.findall(r"`+", value)), default=0)
    fence = "`" * (longest + 1)
    return f"{fence} {value} {fence}"


def render(question, terms, commit, remote, selected):
    lines = [
        "# Architecture brief", "", f"**Question** {literal(question)}", "",
        f"**Git revision** {literal(commit)}", "",
        "**Search terms** " + ", ".join(map(literal, terms)), "",
        "## Source evidence", "",
        "Ranked text matches from the committed snapshot. Verify caller and callee relationships before describing execution order.", "",
    ]
    for path, number, code, *_ in selected:
        label = f"{path}:{number}"
        reference = literal(label)
        if remote and not any(character in label for character in "[]\n"):
            reference = f"[{reference}]({remote}/blob/{commit}/{quote(path)}#L{number})"
        lines.extend([f"- {reference}", f"  {literal(textwrap.shorten(code.strip(), width=160, placeholder=' …'))}"])
    if not selected:
        lines.append("No matches. Try an exact function name, route, or configuration key with `--term`.")
    lines.extend([
        "", "## Execution trace", "",
        "- Entry point and trigger",
        "- Calls and data passed between components",
        "- Configuration, state, and failure handling",
        "", "## Shareable summary", "",
        "<!-- In two or three sentences, explain the flow and the implementation detail a teammate needs to know. Cite the evidence above. -->", "",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="path inside a Git checkout")
    parser.add_argument("question", help="architecture question to investigate")
    parser.add_argument("--term", action="append", default=[], help="search for a symbol or phrase; repeatable")
    parser.add_argument("--path", action="append", default=[], help="restrict search to a repo-relative Git pathspec; repeatable")
    parser.add_argument("--ref", default="HEAD", help="commit, branch, or tag to inspect")
    parser.add_argument("--limit", type=int, choices=range(1, 31), default=8, metavar="1–30")
    args = parser.parse_args()
    try:
        repo = Path(git(args.repo, "rev-parse", "--show-toplevel"))
        commit = git(repo, "rev-parse", "--verify", "--end-of-options", args.ref + "^{commit}")
        remote = github_base(git(repo, "config", "--get", "remote.origin.url", allowed=(0, 1)))
        terms = search_terms(args.question, args.term)
        if not terms:
            parser.error("give a question with searchable words or add --term")
        matches = source_matches(repo, commit, terms, args.path)
        print(render(args.question, terms, commit, remote, select_matches(matches, args.limit)))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
