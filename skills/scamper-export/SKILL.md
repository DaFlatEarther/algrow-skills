---
name: scamper-export
description: Compile the agreed SCAMPER bends into one shareable session document - the source format analysis, the lifecycle verdict, one page per validated bend with its validation video (thumbnail, title, views, channel), and the killed directions. Use at the end of a SCAMPER session, after scamper-validate, once the user has said which bends to export.
---

# SCAMPER Export (Turn 7): the session document

The last step of the workshop. Take the bends the user agreed on, look up their validation videos, and write
one document the user can share, come back to, or hand to a script writer.

The document is written with what the app has: a **Markdown file** plus a **self-contained HTML copy** (opens
in any browser, prints to PDF), saved in the workspace with the Write tool (the user approves the write). A
.docx is not made (see the last section); say so in one line if the user asked for Word.

## Talking to the user
- Plain, short, friendly; no tool names.
- One question at most: which bends to export, only if the user hasn't said.
- End with where the file is and what is in it.

## Needs, from this chat
- the **format fingerprint** from `scamper-analyze` (or the FUSE artifact from `scamper-fuse`);
- the **validated bends** from `scamper-validate` (plus hype overlays from `scamper-hype` if run);
- the user's explicit choice of which bends to include.

Missing fingerprint or bends: say what is missing and ask what to do. **Never export partial data silently,
never export an empty document.**

If the user hasn't named the bends, ask:
```
Which bends go in?
- all validated bends still standing in this chat
- only the ones you approved most recently
- or tell me the bend IDs
```

## The flow

### 1. Gather the bend list
Per bend: working title; format source -> market target; emotional engine; validation reference (video title,
channel, views, date, URL); supply-gap class + biggest competitor; breakout signal (if any); hype overlay with
its timing window (if any); the reasoning. Also the **killed directions** from `scamper-validate`, with the
competitor channels that saturated each (kept for transparency). Add any `scamper-package`, `scamper-wrapper`,
`scamper-clickbait` or `scamper-brief` output the user wants included.

No new research and no re-validation: the bends are already validated.

### 2. Look up each validation video (one sub-agent if there are many)
For each validation video URL: `get_youtube_video_data` (ToolSearch) for the current title, views, channel,
upload date and `thumbnail_url`; `view_thumbnails` to confirm the picture is right. A private, deleted or
failing video: note it ("video private", "couldn't load") and carry on. Never stop the export for one video.

### 3. Write the document
Folder: `scamper/<Niche>/exports/{slug}-{YYYY-MM-DD}/` in the workspace. The slug is the one the user gave, otherwise
the source channel name in kebab case. If the folder exists, add `-2`, `-3`... (never overwrite an export).

`session.md` and `session.html`, both with this structure:
- **Title:** `SCAMPER Session - {source channel} - {date}`
- **1. Source format analysis:** the full format fingerprint.
- **2. Lifecycle verdict:** the stage and what it means strategically.
- **3. Validated bends:** one section per bend (a page break in the HTML copy): working title as a large
  heading; format -> market; emotional engine; the validation video's thumbnail (the `thumbnail_url` image
  in the HTML, the link in the Markdown) with a caption of title, channel, views, date; supply gap + biggest
  competitor; breakout signal; hype overlay and timing window; reasoning.
- **4. Killed directions:** a table of rejected bends and the channels that saturated each.
- Then any extra sections the user asked for (package, branding, briefs, titles).

The HTML copy: one file, inline CSS, readable at phone width, `@media print` page breaks between bends, images
loaded from their YouTube thumbnail URLs.

### 4. Tell the user
```
Export done.
File: scamper/<Niche>/exports/{slug}-{date}/session.html (and session.md)
In it: {N} bends, {M} validation thumbnails, {K} killed directions.
Couldn't load: {list, or "nothing"}
```
Offer `show_visual` with a one-screen summary (bends and their validation videos) if they want to see it here.
This ends the session; the export can always be made again later.

## What this skill does not do
- Re-run validation, add or edit bends (re-run `scamper-validate` or `scamper-generate` for changes).
- Re-analyse the source channel (that's `scamper-analyze`).

## Not in the app yet
- Writing a .docx (Word) file: there is no document toolchain in the app. The export is Markdown + HTML; the
  user can open the HTML in Word or Google Docs, or print it to PDF.
- Full-page screenshots of the validation videos' YouTube pages: the document uses each video's thumbnail and
  its numbers instead.
