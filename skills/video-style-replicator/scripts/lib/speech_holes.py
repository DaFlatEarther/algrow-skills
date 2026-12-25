"""speech_holes.py - passages of a talking film where whisper wrote nothing (used by analyze.py --transcribe and channel words).

With music under the voice, whisper's own silence filter drops whole passages: up to 27 s of speech in one film. Over 5 s
without a word in a talking film is a hole in the text, not a pause. fill() reads those passages again without the filter; what
stays empty is given back, so that nobody counts it in the words a minute or in the pauses.
"""
HOLE_S = 5.0


def gaps(words, end, start=0.0):
    """[(a, b)] over HOLE_S without a word, before the first one and after the last one too. words: [(start, end)] in order"""
    out, at = [], start
    for a, b in words:
        if a - at > HOLE_S:
            out.append((at, a))
        at = max(at, b)
    if end - at > HOLE_S:
        out.append((at, end))
    return out


def _times(segs):
    return sorted((w.start, w.end) for s in segs for w in s.words or [] if w.start is not None and w.end is not None)


def fill(model, path, segs, end, language=None):
    """segs: faster-whisper segments with word times. -> (all segments in order, the holes that stay, words found again)"""
    segs = list(segs)
    holes = gaps(_times(segs), end)
    if not segs or not holes:                               # no word at all: not a talking film
        return segs, [], 0
    clips = [round(x, 2) for a, b in holes for x in (max(0.0, a), min(end, b))]
    again, _ = model.transcribe(str(path), language=language, word_timestamps=True, vad_filter=False, clip_timestamps=clips, condition_on_previous_text=False)
    new = []
    for s in again:
        # whisper invents a sentence over music alone: it is unsure of it, or says it again and again
        sure = s.no_speech_prob < 0.6 and s.avg_logprob > -1.0 and s.compression_ratio < 2.4
        if sure and s.words and any(a - 0.3 <= s.words[0].start and s.words[-1].end <= b + 0.3 for a, b in holes):
            new.append(s)
    segs = sorted(segs + new, key=lambda s: s.start)
    return segs, gaps(_times(segs), end), sum(len(s.words) for s in new)
