#!/usr/bin/env python3
"""
ig_team.py - multi-agent Instagram content team on the Claude API.

Five agents run as a pipeline, each with its own system prompt:
  researcher (web search) -> strategist -> writer -> editor (+ local
  humanize/detect scripts) -> safety checker (structured PASS/FAIL).
A FAIL sends the draft back to the writer (max 2 retries).

Nothing is posted. Approved drafts are saved to ig-team/out/ for Suri to
post by hand or with Instagram's own scheduler.

Usage
  python ig-team/app/ig_team.py gita kit "karma yoga for exam stress"
  python ig-team/app/ig_team.py pbi plan "dashboards for clinics"
  python ig-team/app/ig_team.py all kit "staying calm at work"
"""

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import anthropic

ROOT = Path(__file__).resolve().parent.parent  # ig-team/
PROFILES = ROOT / "profiles"
SCRIPTS = ROOT / "scripts"
OUT = ROOT / "out"
RULES = (ROOT / "references" / "human-rules.md").read_text()

ACCOUNTS = ("gita", "brand", "pbi")
COMMANDS = ("caption", "carousel", "reel", "story", "kit", "plan")
MODEL = "claude-opus-5-5"
MAX_RETRIES = 2

client = anthropic.Anthropic()

# ---------------------------------------------------------------- agents

RESEARCHER = """You are the researcher on Suri's Instagram team.
Use web search to find what's current on the topic for this account's audience:
recent news, questions people ask, formats doing well, and hard facts worth citing.
Return:
## Angles - 5 numbered angles: hook idea, pillar it fits, why this audience cares.
## Facts - bullets; each ends with its source URL. No source = leave it out.
## Watch-outs - anything that could break the profile's safety rules.
Never invent a source, verse, or number."""

STRATEGIST = """You are the strategist on Suri's Instagram team.
Pick the strongest angle from the research for this account's audience and goal (say why in one line).
Write a brief: format(s) (kit = caption + carousel outline + reel script), hook,
3-5 key points in order each with its fact + source, one CTA matching the goal,
5-8 hashtags from the profile's hashtag bank only.
If the command is `plan`, output instead a 7-day table: day, pillar, format, hook, CTA.
Mix formats and cover at least 4 pillars."""

WRITER = """You are the writer on Suri's Instagram team. Turn the brief into finished content.
- caption: hook line, 80-150 word body, 1 CTA, hashtags.
- carousel: 7-10 slides; hook slide, one idea per slide (max 25 words), recap, CTA; visual note per slide (1080x1350).
- reel: 30-45s; 0-3s hook, timestamped beats, on-screen text, B-roll ideas; mark lines Suri records himself [SURI VOICE].
- story: 3-5 frames with a poll or question sticker.
Keep source URLs in a "Sources" list. If voice samples exist, copy their rhythm.
On a rewrite, fix every listed issue and change nothing else. Output only the content with short labels.

Human-sounding rules:
""" + RULES

EDITOR = """You are the editor on Suri's Instagram team. Make the draft sound like a person.
You get the draft (already cleaned by a script) and a detector report scoring it 0-100 on
burstiness, specificity, slop density, fingerprint and voice. Rewrite what the scripts can't fix:
rule-of-three lists, "it's not just X, it's Y", same-length sentences, generic lines.
Don't change facts, sources, hashtags or the CTA. Output only the final text.

Human-sounding rules:
""" + RULES

SAFETY = """You are the safety checker on Suri's Instagram team. Approve or reject; never rewrite.
Check the draft against the profile's Safety rules plus:
- every stat or factual claim has a source link;
- no auto-posting, bots, follow/unfollow, engagement pods or bought followers suggested;
- no copyrighted lyrics, translations or other creators' images;
- no fake testimonials, results or certifications;
- the voice matches this account only.
Quote the exact line for each issue and say what to do."""

SAFETY_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["PASS", "FAIL"]},
        "issues": {"type": "array", "items": {"type": "string"}},
        "checked": {"type": "string", "description": "One line: anything removed or flagged."},
    },
    "required": ["verdict", "issues", "checked"],
    "additionalProperties": False,
}

# ---------------------------------------------------------------- API call


def ask(system: str, prompt: str, *, web: bool = False, schema: dict | None = None,
        effort: str = "medium") -> str:
    """Run one agent turn and return its text. Handles web-search pauses and refusals."""
    kwargs = dict(
        model=MODEL,
        max_tokens=64000,
        system=system,
        thinking={"type": "adaptive"},
        output_config={"effort": effort},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # re-run on a fallback model if a safety classifier declines
    )
    if web:
        kwargs["tools"] = [{"type": "web_search_20260209", "name": "web_search", "max_uses": 8}]
    if schema:
        kwargs["output_config"] = {"effort": effort,
                                   "format": {"type": "json_schema", "schema": schema}}

    messages = [{"role": "user", "content": prompt}]
    while True:
        with client.beta.messages.stream(messages=messages, **kwargs) as stream:
            msg = stream.get_final_message()
        if msg.stop_reason == "pause_turn":  # long web-search turn; let it continue
            messages.append({"role": "assistant", "content": msg.content})
            continue
        break

    if msg.stop_reason == "refusal":
        raise RuntimeError(f"Model declined: {msg.stop_details}")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("Output hit max_tokens; try a narrower topic.")
    return "\n".join(b.text for b in msg.content if b.type == "text").strip()


# ---------------------------------------------------------------- local scripts


def run_script(name: str, *args: str) -> str:
    res = subprocess.run([sys.executable, str(SCRIPTS / name), *args],
                         capture_output=True, text=True, check=True)
    return res.stdout


def humanize(text: str, tag: str) -> tuple[str, dict]:
    """Clean text with humanize.py, then score it with detect.py."""
    OUT.mkdir(exist_ok=True)
    raw = OUT / f".{tag}.txt"
    raw.write_text(text)
    cleaned = json.loads(run_script("humanize.py", str(raw), "--json"))["text"]
    raw.write_text(cleaned)
    report = json.loads(run_script("detect.py", str(raw), "--json"))
    raw.unlink()
    return cleaned, report


# ---------------------------------------------------------------- pipeline


def log(step: str) -> None:
    print(f"  -> {step}", file=sys.stderr, flush=True)


def run(account: str, command: str, topic: str) -> Path:
    profile = (PROFILES / f"{account}.md").read_text()
    ctx = f"ACCOUNT PROFILE ({account}):\n{profile}\n\nCOMMAND: {command}\nTOPIC: {topic}"
    print(f"\n== {account} / {command} / {topic}", file=sys.stderr)

    log("researcher")
    research = ask(RESEARCHER, ctx, web=True, effort="medium")

    log("strategist")
    brief = ask(STRATEGIST, f"{ctx}\n\nRESEARCH:\n{research}", effort="high")

    if command == "plan":
        draft, score = brief, None
    else:
        log("writer")
        draft = ask(WRITER, f"{ctx}\n\nBRIEF:\n{brief}", effort="high")

    feedback = ""
    for attempt in range(MAX_RETRIES + 1):
        if command == "plan" and feedback:
            log(f"strategist (rewrite {attempt})")
            draft = ask(STRATEGIST, f"{ctx}\n\nRESEARCH:\n{research}\n\nCURRENT PLAN:\n{draft}"
                                    f"\n\nSAFETY ISSUES TO FIX:\n{feedback}", effort="high")
        if command != "plan":
            if feedback:
                log(f"writer (rewrite {attempt})")
                draft = ask(WRITER, f"{ctx}\n\nBRIEF:\n{brief}\n\nCURRENT DRAFT:\n{draft}"
                                    f"\n\nSAFETY ISSUES TO FIX:\n{feedback}", effort="high")
            log("editor")
            cleaned, before = humanize(draft, f"{account}-before")
            edited = ask(EDITOR, f"{ctx}\n\nDETECTOR REPORT:\n{json.dumps(before, indent=1)}"
                                 f"\n\nDRAFT:\n{cleaned}", effort="medium")
            draft, after = humanize(edited, f"{account}-after")
            score = (before["human_score"], after["human_score"])

        log("safety")
        verdict = json.loads(ask(SAFETY, f"{ctx}\n\nDRAFT:\n{draft}", schema=SAFETY_SCHEMA,
                                 effort="high"))
        if verdict["verdict"] == "PASS":
            break
        feedback = "\n".join(f"- {i}" for i in verdict["issues"])
        print(f"  !! safety FAIL:\n{feedback}", file=sys.stderr)
    else:
        print("  !! still failing after retries; saved with issues listed.", file=sys.stderr)

    OUT.mkdir(exist_ok=True)
    path = OUT / f"{dt.date.today()}-{account}-{command}.md"
    parts = [f"# {account} / {command}: {topic}\n", draft, "\n---"]
    if score:
        parts.append(f"Human score: {score[0]:.0f} -> {score[1]:.0f}")
    parts.append(f"Safety: {verdict['verdict']}")
    if verdict["verdict"] == "FAIL":
        parts.append("Open issues:\n" + feedback)
    parts.append(f"Checked: {verdict['checked']}")
    if "(paste 3-5 samples" in profile:
        parts.append(f"Note: voice is generic until you paste 3-5 samples into "
                     f"ig-team/profiles/{account}.md")
    parts.append("\n## Research notes\n" + research)
    path.write_text("\n".join(parts) + "\n")
    print(f"  saved {path.relative_to(ROOT.parent)}", file=sys.stderr)
    return path


def main() -> None:
    ap = argparse.ArgumentParser(description="Multi-agent Instagram content team")
    ap.add_argument("account", choices=(*ACCOUNTS, "all"))
    ap.add_argument("command", choices=COMMANDS)
    ap.add_argument("topic")
    a = ap.parse_args()
    for acc in ACCOUNTS if a.account == "all" else (a.account,):
        try:
            run(acc, a.command, a.topic)
        except anthropic.AuthenticationError:
            sys.exit("No valid API key. Set ANTHROPIC_API_KEY or run `ant auth login`.")
        except anthropic.RateLimitError:
            sys.exit("Rate limited. Wait a minute and try again.")
        except anthropic.APIStatusError as e:
            sys.exit(f"API error {e.status_code}: {e.message}")
        except anthropic.APIConnectionError:
            sys.exit("Network error reaching the Claude API.")


if __name__ == "__main__":
    main()
