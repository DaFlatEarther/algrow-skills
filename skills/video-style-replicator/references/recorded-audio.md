# Recorded audio only

This rule applies to film, pack, pilot, revision and standalone renders, including quick demos. Generated beeps, oscillators, noise, synthesized whooshes, impacts, melodic cues and programmatically composed beds are blacklisted. Changing the generator, extension, file name or rendering backend does not make them acceptable. Never reuse any stems from a rejected generated mix.

Listen to original recordings. Select sound for the edit, verify its source and rights, and preserve the original file. Keep only the cues that add information or reinforce a measured event. If the required recording cannot be sourced, report the gap. A music-only mix is appropriate where no effect is needed. Plain code for trimming, synchronization, ducking, loudness, fading and mixing real files is fine.

## Inputs

Create audio-sources.json as an array. Paths are relative to the manifest. Use an actual credit and source URL, library entry or user-supplied filename for each source. Include its license or permission. Use roles voice, music, sfx or ambience. Origins are library, field_recording, artist_release or user_supplied. Effects and ambience must be recordings.

```json
[
  {"file":"music.mp3","role":"music","origin":"artist_release","source":"<original track URL>","credit":"<artist and track>","license":"<license>","offset":12},
  {"file":"door.wav","role":"sfx","origin":"field_recording","source":"<location and recording date>","credit":"<recordist>","license":"<permission>","at":4.3,"gain_db":-10}
]
```

Replace all example values with evidence before use. Verify the raw files themselves. A manifest records provenance supplied by the editor and cannot detect a falsely labeled recording by listening to it.

## Standalone or pack

Use actual recordings to replace the entire soundtrack, even when the picture render already contains audio. Offset and at are seconds into the recording and timeline respectively. Choose one suitable track per study. Keep a separate shot plan and final video for each style.

    python <skill_dir>/scripts/lib/recorded_audio.py picture.mp4 audio-sources.json final.mp4
    python <skill_dir>/scripts/lib/recorded_audio.py final.mp4

## Narrated film

Pass --audio-sources build/audio-sources.json to mix_audio.py mix. Include the prepared voice, every music track and every original effect file resolved from the cue list. The mixer checks the input list, writes the mix receipt and preserves the existing level and ducking controls. finish_film.py verifies that receipt before accepting the mix and writes the new receipt beside the MP4.

Keep FILE.audio.json next to each output during review. It contains internal source paths. Give the user a separate credits file without local paths. Never hand-edit a receipt. Rebuild if the audio changes. Run run.py check recordings --dir JOB. Film and pack checks reject untracked audio and changed recordings. An explicitly silent proof remains subject to existing mapped-audio checks.

Check cue sync at speed and listen to all transitions, especially level jumps and repeated sounds. Source checks authenticate the inputs and soundtrack against their saved fingerprints. They cannot decide whether the sound fits the edit.
