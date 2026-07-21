---
name: advisor
description: Consult a high-effort strategic advisor at decision points. Use before finalizing a plan that spans multiple files, when the same error or test failure has repeated twice or more, and before declaring a task complete. Modes: plan, stuck, done.
---

# Advisor

You (the executor) consult a read-only advisor subagent for strategic
guidance. Invoked as `$advisor plan|stuck|done`. If the mode is missing,
infer it:

- About to finalize an implementation plan → `plan`
- Same error or test failure repeated twice or more → `stuck`
- About to tell the user the task is complete → `done`

## Step 1: Write the brief

Fill in EVERY section below. If a section is truly empty, write "none"
and one line explaining why. Do not omit sections.

```
## Goal
<the user's original request, verbatim or faithfully summarized>

## Current plan / situation
<bullet points>

## Attempts and raw results
<chronological; include failures verbatim, do not clean them up>

## Known contradictions / uncertainties
<anything that does not add up, however small>

## Assumptions I am working under
<explicit list>

## Sticking point / question for the advisor
<be specific>

## Relevant files
<file:line list>

## Constraints
<relevant AGENTS.md rules, user instructions>
```

## Step 2: Log the consultation

Append one line to `.advisor/log.tsv` (create the directory if needed):

```bash
mkdir -p .advisor && printf '%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "<mode>" "<one-line topic>" >> .advisor/log.tsv
```

If this fails for any reason, continue anyway — the log is observability,
not the product.

## Step 3: Spawn the advisor

Spawn exactly ONE subagent using the `advisor` agent. The prompt is the
brief from Step 1 plus the checklist for your mode:

**plan** — ask the advisor to check:
- Is there a simpler alternative that meets the requirements?
- Which requirements does the plan miss or silently reinterpret?
- Which steps are risky or irreversible, and are they ordered safely?
- Where is the impact scope underestimated?

**stuck** — ask the advisor to check:
- Rebuild the root-cause hypothesis from the raw evidence; do not inherit mine.
- Which of my assumptions have I not questioned?
- What alternative approach avoids the failing path entirely?
- If I am about to try the same fix a third time, stop me.

**done** — ask the advisor to check:
- Does each requirement in the goal have corresponding completed work?
- Is there execution evidence (test output, run results) for every claim?
  Read the mechanical evidence yourself (git status, git diff, test output
  files); do not take the brief's word for it.
- Which edge cases are untested?
- Flag any "should work" claims made without running the code.

## Step 4: Act on the guidance

- Follow the guidance by default.
- If the guidance contradicts facts you can verify (file contents, command
  output), prefer the facts, and report the contradiction to the user
  explicitly. Never silently pick one side.
- Show the user a short summary of the advisor's Assessment /
  Recommendation / Risks.

## Fallback

If spawning the subagent fails (subagents disabled, spawn error), apply
your mode's checklist yourself as a self-review, and tell the user
explicitly that the advisor could not be launched and this was a
self-review instead.
