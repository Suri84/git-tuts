# IG Team: multi-agent Instagram content

Five agents work as a team to produce Instagram content for three accounts: **gita**, **brand** and **pbi**.

```
researcher ──► strategist ──► writer ──► editor ──► safety
 (web search)   (angle+brief)  (draft)    (humanize)  PASS / FAIL
                                  ▲                      │
                                  └──── fix issues ◄─────┘  (max 2 retries)
```

| Agent | Job |
|---|---|
| Researcher | Searches the web for trends, angles and facts. Every fact needs a source. |
| Strategist | Picks the best angle and writes the brief: hook, points, CTA, hashtags. For `plan`, writes a 7-day plan. |
| Writer | Writes the caption, carousel, reel script or stories in the account's voice. |
| Editor | Runs `scripts/humanize.py` and `scripts/detect.py`, then rewrites what still sounds machine-made. |
| Safety | Checks the profile's safety rules, sources, and copyright. Sends the draft back if it fails. |

Nothing is posted automatically. You post by hand or with Instagram's own scheduler.

## Ready-to-post folder
Finished posts land in `ready/<date>-<account>/`: `slide-01.png` to `slide-NN.png` (1080x1350) and `caption.txt`. Upload the slides as a carousel, paste the caption, post. To re-render after editing `post.json`: `node ig-team/render/render.js ig-team/ready/<folder>`.

## Setup (do this first)
Open `profiles/gita.md`, `profiles/brand.md` and `profiles/pbi.md` and:
1. Fill in `Handle/name`.
2. Paste 3-5 samples of your own writing under **Voice samples**. Without them the voice stays generic.

## Option 1: Claude Code (no API key)
The agents are in `.claude/agents/` and the orchestrator is `.claude/skills/ig-team/`. In Claude Code, opened in this repo:

```
/ig-team gita kit karma yoga for exam stress
/ig-team brand carousel LCR explained in 60 seconds
/ig-team pbi plan dashboards for clinics
/ig-team all plan
```

## Option 2: Python app (Claude API)
```
pip install -r ig-team/app/requirements.txt
export ANTHROPIC_API_KEY=...        # or: ant auth login
python ig-team/app/ig_team.py gita kit "karma yoga for exam stress"
python ig-team/app/ig_team.py all plan "this week"
```
Output goes to `ig-team/out/<date>-<account>-<command>.md`. Each file has the content, the human score before and after editing, the safety verdict, and the research notes.

Commands: `caption`, `carousel`, `reel`, `story`, `kit` (caption + carousel + reel), `plan` (7 days).

**Cost:** every run makes 5+ Claude API calls (more on retries) plus web searches, billed to your API account. Running `all` triples that.

## Credits
`scripts/` comes from instagram-agent-skill by Jake Schincariol (MIT). See `LICENSE` and `NOTICE`.
