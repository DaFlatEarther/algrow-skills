# Checking a bodycam compilation

## Self check (before every render)
- `studio_review` fails and warnings: fix each, or accept it knowingly and write why in `notes.md`.
- Every built clip: no digital silence. Dashcams are often released without audio (13 s of silence once opened a
  montage). `studio_analyze_media` on the source range; a silent dashcam moment goes in a payoff under narration, never
  in the montage.
- `studio_look` on every clip near its start and end (credits, logos, crop edges) and at every overlay moment (labels
  beside faces, title card readable, nothing over the credit or captions).
- Read every board item at full size: spelling, facts match the plan's sources, every highlight lands on its words,
  nothing important off-frame.
- Every caption against the source transcript; every COMING UP and tease paid off later; the payoff check passes.

## Defects (fix before delivering)
- **P0**: a silent clip; another channel's logo, "Coming up", subscribe pop-up, intro/end card or mugshot card on
  screen; a wrong caption; a truncated source (video shorter than audio); a missing narration word (a numbers check
  can be the transcript writing "$500" for "five-hundred-dollar", or a missed fast first word: listen); a teased moment
  that never comes back; narration inside the montage; an excerpt or crop that suggests something the full footage
  contradicts; two incidents cut to look like one; an outcome the footage and records don't support.
- **P1**: a blurred-document patch, a covered lens, a sliver of cropped text at a frame edge, a caption touching the
  credit, a clip cut mid-sentence, no fade at the end; an opening under 180 s with no reason; the montage giving away an
  outcome or showing a moment twice; three incidents of one kind back to back; narration over 25 %, or narration that
  describes the picture or repeats audible dialogue; readable private details.
- **P2**: a soft upscale from a heavy crop (report it).

## Render and review
`studio_render`, then `studio_review` inspect (cuts, graphic entrances and exits, opening, ending) and record an honest
note per checkpoint. `studio_look source: "export"` at the hook, the montage's end, two payoffs and the ending. Fix,
render, review again.

## Description file
Write it into the project (`description.txt`) and give it to the user: the title, 2-3 lines on what's inside, one
SOURCES line per incident (agency, place, date, source URL), the music credit if a bed was used, then:

> This video is for news, commentary and educational purposes. All persons shown are presumed innocent unless proven
> guilty in a court of law. Bodycam footage is public record released by the agencies credited on screen.

Example:
> Craziest Police Bodycam Moments
>
> A wanted man who called the cops on himself over cold fries, a drunk Amish driver whose horse did all the driving,
> and a 73-year-old who just wanted to know: what stop sign?
>
> SOURCES
> Kennesaw Police Department, Kennesaw, Georgia, August 5, 2022: https://youtu.be/_bSdesspko8
> Orwell Police Department, Orwell, Ohio, May 14, 2022: https://youtu.be/oItA4HE0cT0
> Daytona Beach Police Department, Daytona Beach, Florida, May 10, 2025: https://youtu.be/-O8rL5GUXEI
