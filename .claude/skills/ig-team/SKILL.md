---
name: ig-team
description: Run Suri's multi-agent Instagram team (researcher, strategist, writer, editor, safety checker) for the gita, brand or pbi account. Use when Suri types /ig-team or asks the team to make Instagram content or a weekly plan.
---

# IG Team orchestrator

Usage: `/ig-team <account> <command> <topic>`
- account: `gita` | `brand` | `pbi` | `all` (run the pipeline once per account)
- command: `caption` | `carousel` | `reel` | `story` | `kit` (default) | `plan`

If the account is missing, infer it (scripture -> gita; risk, BA/PM, AI at work -> brand; Power BI, dashboards -> pbi). If still unclear, ask one question.

## Pipeline
Run these subagents in order with the Agent tool. Pass each one the account, command, topic, and the full output of the step before it.

1. **ig-researcher**: angles, sourced facts, watch-outs.
2. **ig-strategist**: picks the angle and writes the brief (or the 7-day plan).
3. **ig-writer**: drafts the content.
4. **ig-editor**: humanizes it and reports the human score.
5. **ig-safety**: PASS or FAIL.
   - On FAIL: send the issues back to **ig-writer**, then **ig-editor**, then **ig-safety** again. Stop after 2 retries and show Suri the remaining issues.

For `plan`, skip writer and editor: run researcher -> strategist -> safety.
For `all`, run the accounts one after another, never mixing their outputs.

## Output: ready to post, no work left for Suri
For every approved carousel or kit, write `ig-team/ready/<date>-<account>/post.json` in the same shape as the existing examples there (`account`, `handle`, `slides` with types hook | text | quote | code | dashboard | cta, `caption`). Then run:

    node ig-team/render/render.js ig-team/ready/<date>-<account>

This writes `slide-01.png`... (1080x1350) and `caption.txt`. View the slides, fix anything that overflows or looks off, re-render, then commit and push, and send Suri the PNGs and caption with SendUserFile. Reels: save the script as `reel.md` in the same folder.
Nothing gets posted automatically. Suri posts by hand or with Instagram's own scheduler.
If the profile's Voice samples section is empty, say once: "Voice is generic until you paste 3-5 samples into ig-team/profiles/<account>.md."
