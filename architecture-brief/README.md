# Architecture Brief

A small Python CLI for investigating an unfamiliar Git repository and producing a Markdown handoff. Ask a question about a workflow, endpoint, or configuration detail. The brief gives you ranked source references tied to one commit, plus space to record the execution trace and explain it to a teammate.

## Run it

Requires Python 3.9+ and Git. No external Python packages or model credentials are needed.

```sh
python3 architecture-brief/brief.py /path/to/checkout \
  "Where does the scheduler retry a failed workflow?" \
  --term retry --path src > workflow-retries.md
```

Use an exact function name, route, or configuration key with `--term` to target the search. Repeat `--path` to include multiple directories. Pass `--ref` to inspect a branch, tag, or commit other than the checked-out commit.

## From source to handoff

1. Start with a question you could ask a teammate.
2. Open the ranked references and follow the caller, callee, and data passed between them.
3. Fill in the trace and summarize the implementation detail someone needs to know.
4. Review the excerpts before committing or sharing the brief. Only share source you have permission to disclose.

The tool reads committed files and runs locally. For GitHub origins it emits commit-pinned links, which require the referenced commit to exist on GitHub. The ranking uses text matches and gives a tiebreak to common declarations. It can surface clues in workflow configuration or code. Confirm actual control flow in the source before sharing conclusions.
