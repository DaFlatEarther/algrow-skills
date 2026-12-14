# Film reference comparison

## Plan from observed editing decisions

For every designed beat, inspect a nearby example with the same narrative function in the source. Pick the actual source device ID and give it its own shot. The agent makes this choice from the narration and the measured trigger list. Do not ask the user to select shots. Record the ID in the plan as "reference_device" and keep it through timeline generation. Leave plain B-roll alone. If a date leads to an announcement, split the calendar and the announcement. If a source normally uses a plain title here, keep that treatment.

Run the ordinary status command after building the timeline. It writes build/reference-beats.json from the plan, timed narration lines, and the measured style. Check the coverage against the script and the device triggers. The same process applies to every item in the device catalog. The lookup combines the job's style.json device IDs, their declared categories and device outputs from reap/inventory/CATEGORIES.md. English and French cues and shot types can suggest measured devices. They cannot establish an edit's meaning. Compare every assignment to the actual examples. Resolve ambiguous, missing or misleading cues in the plan. Preserve ordinary footage between designed shots.

## Assignments and evidence

Use one of these shot forms inside the existing shots list. Times are absolute film seconds. Keep IDs consistent across planning and export.

```json
[
  {"id":"a","start":0,"end":3,"reference_device":"D01","techniques":["camera","sound"]},
  {"id":"b","start":3,"end":6,"reference_devices":["D02","D03"]},
  {"id":"c","start":6,"end":9,"reference_beats":[{"device":"D04","start":6.2,"end":7.5},{"device":"D05","start":7.5,"end":9}]},
  {"id":"d","start":9,"end":12,"reference_category":"charts"}
]
```

Use reference_devices only for simultaneous treatments with comparable framing. For a layered graphic, prefer a measured example of the composite. Use reference_beats for successive changes within a shot. Extra techniques add measured roles to a device. Presets, type roles and SFX IDs alone are not visual device IDs. Resolve a category with multiple plausible devices by examining their triggers and choosing the actual ID. For an unfamiliar effect, register its own device, name its trigger, describe its motion and save the evidence. Never force it into the closest available renderer.

Extract one contiguous sequence per device. Include entry, hold and exit, with pictures immediately before and after a transition. Use at least three distinct sample times and enough frames to see fast changes. Example for a two-second beat centered on 18 seconds in a local source file:

    python <skill_dir>/scripts/analyze.py frames SOURCE.mp4 --at 18 --span 2 --fps 15 --out JOB/reap/style/zoom/D01

Check a second occurrence where available. Separate repeated choices from incidental colors, subjects and transitions. Use the timing and scale of the reference. For every technique identify what carries the information, what moves, what stays fixed, the audio cue and when the viewer gets to read the result. Compare real inputs at their longest label, busiest frame and fastest change. Use [full passage review](sequence-coverage.md) to check coverage before judging the result. A review restricted to hand-selected windows must be labelled partial.

## Build the content before styling

For a written announcement, obtain the source article and check its date and exact claim. Record the URL, artwork provenance and any reconstruction in CREDITS.md. Use a short accurate excerpt. Keep the publication context visible, preserve a readable hold and time the emphasis to the claim. Use original or cleared assets. When an angle is flagged, remove the rotation from the text and all parents. Keep the underlying scene, source information, movement and emphasis.

For a dark scrolling article with a red sweep observed in the reference, use the included HyperFrames treatment. It is not a default for other channels. Create a JSON file with publisher, date, headline, emphasis, subtitle, excerpt, duration in seconds (1.2 to 8), photo, font, grain and gsap. The last four are local file paths relative to that JSON. Use a wide editorial photo, an Inter-compatible variable font, a grain texture and the project's local GSAP script. Keep the headline and emphasis to one line each.

    python <skill_dir>/scripts/lib/document_shot.py build/article.json --out build/article-render
    npx hyperframes render build/article-render --fps 30 --output build/article.mp4

Use the film frame rate. Inspect the insert, place it on the planned beat with zero extra preroll, and keep the mix continuous. Alternatively adapt its editable HTML inside the main composition. The renderer includes no channel-specific artwork, copy or voice.

## Verify the actual export

    python <skill_dir>/scripts/run.py check fidelity --dir JOB

Each pass resamples the current MP4. The comparison uses reap/style/zoom/DEVICE/frame_*.jpg. Missing evidence must be extracted from the reference. In review/fidelity, the upper strip is the source and the lower strip is the export. For document shots, the check compares surrounding detail and the growth of red emphasis when it appears in the source. Require upward page motion only when the measured scroll reference also moves appreciably upward. The shared checks measure changes in motion, tonal balance, density, color and composition. Additional comparisons cover structure in diagrams and interfaces, lettering coverage, stable backgrounds, overlay texture, sweeps, flashes, blended transitions and supported camera directions. Audio-tagged beats are checked for a non-silent stream. Inspect cue identity and sync by ear. A shot may clear the numeric checks with incorrect content, timing, typography or staging. The output comparison.json records the measurements and any problems. Do not equate a pass with an approved style.

Inspect the sequence at playback speed. Record the paired filename, visible content, timing and residual differences in review/BYEYE.md. For any failure, change the builder, render the affected interval, reassemble and rerun the comparison and delivery checks. If an asset is unavailable or the reference does not support a clear decision, report that gap. Never use a dismissal to approve a different scene. On a revision preserve everything that worked unless the user changes it.
