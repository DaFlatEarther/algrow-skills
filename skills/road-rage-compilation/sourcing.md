# Finding the incidents

## What qualifies
- **A genuine road rager AND police, both on camera.** The rager gets out, yells, tailgates, brake-checks, rams,
  smashes, points a gun or throws things. Then police arrive, pull them over or arrest them, or a court result follows.
  Bad driving with no rage, and rage with no police, are both out ("clips not road ragers" was a client complaint).
- **Allowed sources**: police or sheriff releases (agency channels with dashcam, bodycam, aerial or traffic cameras)
  and dashcam owners' own uploads. Check the description for "no compilations" or licensing lines first (an uploader
  who writes "Feel free to use this clip on your channel" is fine; one who forbids compilation use is out).
- **Never**: TV news or agency footage (AP, Reuters, local stations), re-upload or compilation channels, licensed clips
  (ViralHog, Newsflare, Storyful, Jukin, "for licensing contact ...").
- **Facts only from the uploader's or police description, or the release's own captions.** No guessing, no Reddit
  comments. Check every car model before naming it: viewers correct wrong car IDs in the comments.
- **Calm or vlog-like stretches are cut.** Each incident earns its time with action, the cops arriving, or the payoff.
- **Don't reuse a source from an earlier video** unless the user asks. Keep the used video ids in the channel rules.

Turned-down examples: a taxi argument with no police; brake checks with no police; a licensed clip; a clip where it
was unclear what happened.

## Scout brief (two sub-agents in parallel, ~45 min each)
Split by source type: scout A covers US police and sheriff releases; scout B covers UK, Canada and Australia police
releases plus dashcam uploaders. Brief:

> Find 10+ road-rage incidents where the rager AND the police are both on camera, for a karma compilation.
> Sources: official police/sheriff channels or the dashcam owner's own upload, never news, licensed or re-upload
> channels. Search `"road rage" sheriff bodycam`, `"road rage" arrest dashcam police release`, `road rage
> "high-risk traffic stop"`, `brake check road rage pulled over`, `"road rage" unmarked police car`, and the same with
> "UK police", "Ontario", "Australia" (Algrow `youtube_search`, about 15 results each). For each candidate return: id,
> channel, duration, views, upload date, place, a 2-line summary from the DESCRIPTION, the timestamps where the rage and
> the police are visible, burned-in text (captions, stamps, OSD), whether it has real audio, and any licence or "no
> reuse" line. Reject: no police on camera, news or licensed, under 15 s of usable action, or facts that can't be
> confirmed from the description.

Two scouts found about 10 usable incidents for 10 minutes. Plan the length around what you have.

## Download and inspect
- `download_video` at 1080p; a long release as a section from 0:00 (e.g. 0:00-4:00) so times stay in the video's own
  time. Save the description (`get_youtube_video_data`) into the plan: it is the fact base.
- `studio_inspect_media` every ~2 s across the source to find the moments.

## Removing burned-in text (no burned-in source text, ever)
- Crop it out in the cut (scale the clip's box past the frame and offset it; same factor in width and height). Measure
  on a frame. Typical police-caption crops scaled the picture 1.18-1.22x.
- Each camera angle of a release can carry its text in a different place (an in-car Axon stamp sat lower than the
  bodycam's; an aerial had a compass letter): every angle gets its own crop.
- Inpainting failed (smudge bands): crop, or hold a clean frame.
- After cutting, look at every clip's top band (0-14 % of the height) and bottom band (74-98.5 %) on several frames,
  and for jump cuts inside the clip.

## The description
`description.txt` in the project:

> When Road Ragers Get Humbled By Cops (10-minute version)
>
> Clips (credit to the original uploaders):
> - BMW driver targets a coach carrying 80 children, guilty of dangerous driving (Essex) - Essex Police: <url>
> - Mercedes driver points a handgun at two men, arrested (Mulberry, Florida) - Polk County Sheriff's Office: <url>
> - ... one line per clip: what happens, the result, the place - the uploader: the link
>
> Music by Kevin MacLeod (incompetech.com), licensed under Creative Commons: By Attribution 4.0 License
> http://creativecommons.org/licenses/by/4.0/
> - "<every track used>"
>
> Disclaimer: third-party footage transformed with original commentary, voiceover and editing for road-safety awareness
> (Fair Use). Do not attempt or replicate any dangerous actions shown.
>
> Font: Komika Axis by Apostrophic Labs (freeware).

## Worked script (approved, Carter voice)
> In Essex, England, this BMW driver picked a fight with a coach. A coach carrying eighty kids.
>
> He cut in front of it, then braked hard, right in its path.
>
> So the coach driver left the main road to get away from him. And this guy reversed back down the carriageway to
> follow.
>
> Yes. He is reversing. On a dual carriageway.
>
> Then he got out of his car, to keep yelling at the driver.
>
> The coach driver called Essex Police, and officers tracked him down and arrested him.
>
> He pleaded guilty to dangerous driving, and got six months in prison, suspended for a year.
>
> In Kent, this guy got so angry in traffic, he left his car door wide open in the middle of the lane. / And marched over
> to give that driver a piece of his mind. / Bad timing, buddy. / And just like that, he remembered he had somewhere else
> to be.
>
> In Mulberry, Florida, this Mercedes driver passed a pickup truck, then brake-checked it. / Then he leaned out of his
> window, pointed a handgun at the two men inside, and yelled that he would blow their brains out. / Problem is, their
> dashcam got a perfect picture of his face. / Smile for the camera. / When deputies found him, he admitted it was him in
> the picture, and they recovered the pistol. / Two counts of aggravated assault with a deadly weapon.
