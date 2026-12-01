#!/usr/bin/env python3
"""Second opinion before delivery.   tools/sv review <round>      (run tools/sv qa pre first)
Tries, in order: 1) ChatGPT through the Codex CLI (the client's ChatGPT plan, no API key), 2) a fresh Claude through the
Claude Code CLI (the client's Claude plan), 3) prints REVIEWER=self with exact instructions for a context-free review.
Writes qa/review_prompt_<round>.md (prompt + image list) and qa/review_<round>.md (the answer).
The reviewer must judge the video from the frames only, never from what we meant to do."""
import glob, json, os, shutil, subprocess, sys

P = os.environ.get("PROJ") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QA = os.path.join(P, "qa")
rnd = sys.argv[1] if len(sys.argv) > 1 else "1"


def read(p, n=9000):
    try:
        t = open(os.path.join(P, p)).read()
        return t if len(t) <= n else t[:n] + "\n[...cut...]"
    except FileNotFoundError:
        return f"(missing: {p})"


imgs = sorted(glob.glob(os.path.join(QA, "side_*.jpg")))[:4] + sorted(glob.glob(os.path.join(QA, "ours_*.jpg")))[:4]
stills = sorted(glob.glob(os.path.join(P, "research", "scan", "*", "stills", "text_*.jpg")))[:2]
imgs += stills
manifest = {}
try:
    manifest = json.load(open(os.path.join(P, "manifest.json")))
except Exception:
    pass

prompt = f"""You are the senior video editor who signs off a YouTube video before it goes to a paying client. The client
cannot give feedback or ask for changes, so anything you miss ships. Your job: compare OUR video with the CHANNEL we were
asked to copy the editing style of, and find what is wrong. Be concrete and strict about big problems; don't invent
problems you can't see in the frames.

CHANNEL: {manifest.get('channel', '?')}   VIDEO: {manifest.get('title', '?')}
What the client asked for: {manifest.get('brief', '-')}

## The channel's style (our written spec, from measuring 4 of its videos)
{read('research/STYLE_SPEC.md')}

## Automatic checks (qa/report.md)
{read('qa/report.md', 5000)}

## Images (open every one)
""" + "\n".join(f"- {p}" + ("   <- REFERENCE left | OURS right, same moments" if "side_" in p else "   <- our frames, labelled time + what is on screen" if "ours_" in p else "   <- reference close-up (captions / titles)") for p in imgs) + """

## What the editor can change (so your fixes are doable)
Shots: picture per moment (video / still / card / quote / split / framed / fit-with-blur), camera move (push, pull, pans,
punch-ins on a word, shake), transition into the shot (cut, fade, dip, flash, whip, zoom, slide, blur, glitch, light leak),
colour look (CSS filter, B&W, tint, vignette, grain, letterbox, VHS), footage swaps (new search), crop.
Text: captions (font = any Google font, size, colour, active-word colour, outline, shadow, box, position, words per caption,
upper case, animation), kinetic text, section titles, lower thirds, counters, circles/arrows/boxes, stickers, headline
cards, lists, subscribe button. Audio: music track per section + its level, sound effects per action + level, voice level.
Not possible: re-shooting, hand animation, 3D, a presenter on camera.

## Check especially
1. Does it LOOK like the channel at a glance (caption look, pacing, graphics, colour, framing)? Name each mismatch.
2. Hook (first 30 s): as fast and as dense as the channel's?
3. Broken things: text cut off / overlapping / unreadable, captions over important faces or titles, black or frozen
   frames, watermarks / foreign logos / burned-in subtitles in our footage, wrong or off-topic pictures, the same clip
   twice, low-resolution stills, pictures that don't match what is being said (use the labels).
4. Anything that would embarrass us in front of the client.

## Answer EXACTLY in this format
VERDICT: SHIP or FIX
STYLE MATCH: n/10 - one line why
BIG PROBLEMS (client would reject):
1. [time or frame label] what is wrong - why it matters - FIX: exact change
(or "none")
SMALL PROBLEMS:
1. [time] ... - FIX: ...
(or "none")
FIX PROMPT:
<one block of numbered, concrete instructions the editor can apply directly, biggest first. Quote times. No vague advice
like "improve pacing" - say "add 2 cuts between 0:04 and 0:09, cut on the words ...".>
"""
pf = os.path.join(QA, f"review_prompt_{rnd}.md")
open(pf, "w").write(prompt)
print(f"prompt -> {pf} ({len(imgs)} images)")

ans = os.path.join(QA, f"review_{rnd}.md")
ask = prompt + "\n\nThe images are listed above - open every one. Do not run commands; just answer."


def ok_answer():
    return os.path.exists(ans) and os.path.getsize(ans) > 80 and "VERDICT" in open(ans).read()


# 1) ChatGPT through the Codex CLI (the client's ChatGPT plan, no API key)
codex = shutil.which("codex") or os.path.expanduser("~/.local/node/bin/codex")
if os.environ.get("REVIEWER") in (None, "", "chatgpt") and codex and os.path.exists(codex):
    r = subprocess.run([codex, "login", "status"], capture_output=True, text=True)
    if r.returncode == 0 and "logged in" in (r.stdout + r.stderr).lower():
        cmd = [codex, "exec", "--skip-git-repo-check", "--ephemeral", "--sandbox", "read-only", "-C", P, "-o", ans]
        for im in imgs:
            cmd += ["-i", im]
        cmd += ["-"]
        print("asking ChatGPT (Codex) ... (1-4 min)")
        try:
            subprocess.run(cmd, input=ask, capture_output=True, text=True, timeout=900)
        except subprocess.TimeoutExpired:
            pass
        if ok_answer():
            print(open(ans).read()); print(f"\nREVIEWER=chatgpt -> {ans}"); sys.exit(0)
        print("ChatGPT review failed - trying the next reviewer")
    else:
        print("Codex is installed but not signed in (run once in Terminal: ~/.local/node/bin/codex login) - trying the next reviewer")

# 2) a fresh Claude through the Claude Code command line (the client's Claude plan) - sees only the prompt + images
claude = shutil.which("claude") or next((p for p in (os.path.expanduser("~/.local/bin/claude"), os.path.expanduser("~/.claude/local/claude"))
                                         if os.path.exists(p)), None)
if os.environ.get("REVIEWER") in (None, "", "chatgpt", "claude") and claude:
    print("asking a fresh Claude (Claude Code CLI) ... (2-6 min)")
    try:
        r = subprocess.run([claude, "-p", ask, "--allowedTools", "Read", "--output-format", "text"], capture_output=True, text=True,
                           timeout=1200, cwd=P)
        if "VERDICT" in r.stdout:
            open(ans, "w").write(r.stdout.strip() + "\n")
    except subprocess.TimeoutExpired:
        pass
    if ok_answer():
        print(open(ans).read()); print(f"\nREVIEWER=claude-cli -> {ans}"); sys.exit(0)
    print("Claude CLI review failed")

# 3) no outside reviewer: the agent reviews itself, strictly (a sub-agent with no context if the agent can start one)
print(f"REVIEWER=self: no outside reviewer worked. If you can start a sub-agent, give it ONLY: \"Read {pf} and every image it "
      f"lists, answer exactly in its format, save to {ans}\". Otherwise do it yourself: open {pf} and every image as if you had "
      f"never seen this project, answer in its format, save to {ans}. Be harsher than you want to be.")
sys.exit(3)
