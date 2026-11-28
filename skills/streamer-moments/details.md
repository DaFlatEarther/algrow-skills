# Streamer Moments: details

## 1. Finding footage
Rank sources for each moment, best first:
1. **The streamer's own upload** (main or VOD / "LIVE" channel): clean, 1080p, their own overlay.
2. **Full-video / full-VOD re-uploads** with no logo of their own ("Full Video with Chat", "FULL STREAM VOD" channels).
   Inspect for logos.
3. Clip channels (Shorts-style 30-60 s clips): often watermarked, music added, too short for narration B-roll. Last
   resort, crop.

**Never** another compilation or commentary channel's edit as a source (Nocty, Atozy, Conflext, Dr Mystery, Visual
Venture, penguinz0, DuaneTV, "<X> Reacts To..."): their narration, music and cuts are on the audio.

**Titles lie.** "Someone Tried To Rob My Girlfriend..." was a store worker grabbing her, not the robbery. Confirm the
moment in the transcript (`get_video_transcript`, search it for the key words: "robbed", "911") before downloading,
then take exact timings.

Searches (`youtube_search`; `get_youtube_video_data` for date and channel):
- `"<streamer> <incident words>"`, `"<streamer> gets <verb> live"`, `"<streamer> full video <incident>"`
- `"streamer <incident words> live on stream"` finds candidates (mostly compilations: mine their titles and chapters for
  moments, then search each by streamer name for the original).
Prefer 1080p; ask `download_video` for 1080p even when a listing shows 360p.

Download timing seen: a sectioned 21 min of a 1080p60 VOD took ~11 min; start downloads right after picking.

## 2. Crops, overlays, credits
- **Keep the streamer's own overlay** (KICK.COM/N3ON bottom-left, "K @JACKDOHERTY" bottom-centre, ISHOWSPEED tags).
- **Crop away other channels' branding**: clip-channel logos, subscribe pop-ups, "Coming up", intro/end cards, added
  music stretches. Keep 16:9 (same scale in width and height on the clip's box). Crops below ~75 % look soft: report.
- Prefer 16:9 sources. A 9:16 phone stream fills the frame only with a very heavy crop: skip it unless essential (or
  use fill blur via `studio_format` for that clip and say so).
- Credit: "N3on / Kick", "Jack Doherty / Kick", "Kai Cenat / Twitch".
- Captions at 98 px from the bottom clear bottom-centre tags; if a stream's overlay is taller, check a still.

## 3. Narration B-roll
Each narration block shows that story's stream from clean ranges OUTSIDE every clip window (the streamer on the phone,
showing the charges, at the counter, telling the story afterwards), muted, slow push 1.0 > 1.06. List the ranges in the
plan per source (what each shows), and change range on the phrase that names something else ("to a girlfriend" > the
girlfriend's stream). B-roll must never contradict the narration (wrong place or person).

## 4. Writing the script
Shape for 15 minutes (900 s, land 810-990 s):
- **Teaser** (one block, ~10-15 s): "From <moment 1>, to <moment 2>... These are the times streamers <title verb> on
  stream."
- **12-14 stories, 55-75 s each.** Per story: cold open clip (5-10 s, the loudest line) > setup (10-15 s: who, where,
  what they say happened) > 2-3 clips (5-15 s) with 1-2 sentence bridges > payoff clip > **joke bridge** into the next.
- The bridge is the format's signature: link the two stories by a shared detail ("N3on lost his card, his money and his
  whole afternoon. But at least nobody climbed into his ride. Jack Doherty's girlfriend was not so lucky.").
- Close on a dry one-liner ("But hey, the stream did numbers.").
- Voice: casual, cheeky, quick; short sentences; one joke per story, never mean about victims. Numbers as words ("two
  thousand dollars").

Worked example (approved 2-min test):
> From a streamer who says a drive-thru worker went shopping on his card, to a girlfriend who got robbed while her
> boyfriend was live. These are the times streamers got robbed on stream.
>
> [clip 8:00-8:10] Kick streamer N3on says a Jack in the Box worker handed back his receipt but kept his card. By the next
> day, someone had paid a T-Mobile bill and gone shopping at Victoria's Secret. When nobody would call the manager, he
> went for the nuclear option. [clip] [clip] Dispatch passed him over to the non-emergency line, and the wait began.
> According to N3on, officers did show up. Just not for very long. [clip]
>
> So N3on lost his card, his money and his whole afternoon. But at least nobody climbed into his ride. Jack Doherty's
> girlfriend was not so lucky. [clip] In the summer of 2024, Jack was streaming in Compton, California, while his
> girlfriend waited alone in their party van. Then a stranger climbed in, looking for money.
> [clip] [clip] Yep. Jack had ended the stream, then, by his own admission, talked her into a quick clip and went live
> again. Later they found her wallet was gone, with her ID, her cards and around a thousand dollars. But hey, the
> stream did numbers.

## 5. Facts and safety
- Most stories are only the streamer's account: "he says", "according to N3on". Never state that a named or
  identifiable non-streamer (an employee, a bystander, a "thief") committed a crime.
- Don't name private people; streamers and public figures only. Never show addresses, plates or phone numbers (crop or
  skip the stretch).
- Place and date only from the streamer's own words, the upload date ("in the summer of 2024") or news. Unknown: leave
  it out.
- Skip moments built on serious injury, sexual assault, minors in danger, or slurs. The tone is chaotic-funny.

## 6. Profanity
- Pick clip edges that end before the swearing when the line still lands.
- Otherwise bleep the word's range (from the word times, +-0.05 s).
- The first 30 s (teaser + first cold open) clean for ad suitability. Cut around slurs entirely, never bleep-and-keep.
- Caption groups with profanity are dropped.

## 7. Clip captions
1. Get each clip's words from the source's YouTube transcript.
2. Stream audio loses phone calls, people off-mic and quiet lines (a 911 dispatcher and a quiet "nothing, he didn't do
   anything to me" were missing). Fill gaps only with words you can confirm.
3. Where transcripts disagree on the words that matter ("we're getting robbed" vs "blocked in"), caption only the sure
   words. A wrong caption is worse than none.
4. After assembling, read every clip's captions. A missing last word ("DO" instead of "DO IT.") means the clip ends
   before the word's end: move the clip end into the next pause.

## 8. QA defects (fix before handing over)
- **P0**: another channel's logo, subscribe pop-up, "Coming up", end card; a wrong caption; a name or claim stated as
  fact that is only the streamer's account; an unbleeped f-word in the first 30 s; a truncated source; a missing
  narration word.
- **P1**: a caption touching a stream overlay or the credit; a clip cut mid-word; B-roll that contradicts the narration;
  the same stream moment shown twice (outside cold opens); no fade at the end.
- **P2**: a soft upscale from a heavy crop, uncaptioned stretches (report both).

## 9. Description file
`description.txt` in the project: title, 2-3 lines on what's inside, one SOURCES line per story (streamer, platform,
upload title, date, URL), then:

> This video is for news, commentary and entertainment purposes. Events are described as the streamers told them on
> stream; no one shown has been charged with a crime in connection with these clips.

Adjust the last clause if a story did involve a charge (state only what news reported).
