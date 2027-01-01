"""first_use.py - the few questions of the first use on this computer: the words the user sees, the command that saves each answer, and the blocks run.py and
onboard.py print for the agent. At most four questions and one link, asked once, all in one message. What the scripts can see themselves is said, never asked.

The answers are kept by profile_file.py. The scripts never wait for a person: they print, the agent asks. So a run with nobody there cannot hang."""
import computer
import host
import priority
import profile_file as pf

ORDER = ("downloads", "voice", "music", "power", "channel")


def questions(p=None, key=False, given=()):
    """the questions still to ask, as data (an app can draw them as buttons: `onboard.py ask --json`). p: the answers of now, when they are asked again;
    key: there is an Algrow key; given: what the user has already said (ids)"""
    Q = [dict(id="downloads", ask="How should I download video clips?", options=[
            ("A", "Algrow downloader: the fastest" + ("" if key else " (needs an Algrow account)"), "--downloads algrow"),
            ("B", "My own proxies: works fine (tell me where the text file with them is)", '--downloads proxies --proxies-file "PATH"'),
            ("C", "My own internet connection: slower, and some footage may be missing", "--downloads home")], recommended="A" if key else "C",
            why="With C, YouTube can block your connection for an hour or more when too much is asked. So I go slowly and stop at the first sign of it."),
         dict(id="voice", ask="Which voice should your videos have?", options=[
            ("A", "This voice ID (paste it): I make the voice-over from your script", '--voice-id "ID"'),
            ("B", "My own voice-over: I give you an mp3 for each video", "--voice own")], recommended="A",
            why="You have no voice ID? Tell me how the voice should sound, and I send you three to listen to. I make it with " + ("your Algrow voices" if host.VOICE else "the voice service you already have here: Algrow, ElevenLabs or another one") +
                ". Nothing to prepare now: I ask for your script or your voice-over when we start a video."),
         dict(id="music", ask="Do you want music in your videos?", options=[
            ("A", "Yes", "--music yes"), ("B", "No", "--music no"), ("C", "Ask me for each video", "--music each")], recommended="A",
            why="I only use free music that is allowed on videos that earn money. You get the credit lines ready to paste into the description. "
                "You can also give me tracks of your own."),
         dict(id="power", ask="How much of your computer may I use?", options=[
            ("A", "Keep it usable, I work on it too", "--power usable"), ("B", "Full power", "--power full")], recommended="A",
            why="Full power is faster, but your other programs can get slow. You can tell me to slow down at any time."),
         dict(id="channel", ask="Paste the link of the channel whose style you want.", options=[], recommended="", save='--channel "LINK"',
            why="I measure it and rebuild its effects as your brand kit. You can add effects from other channels later.")]
    given = {*given, *host.ANSWERED}
    now = {} if not p else dict(downloads=p["downloads"], voice="--voice own" if p["voice"] == "own" else "--voice-id" if p["voice_id"] else "", music=p["music"], power=p["power"])
    out = []
    for q in Q:
        if q["id"] in given:
            continue
        if p and q["options"]:
            q["now"] = next((k for k, _, save in q["options"] if (now[q["id"]] in save if now[q["id"]] else not save)), "")
            if not q["now"] and q["id"] == "power":              # power light: a choice without a letter
                q["why"] += " Your answer now: as little of the computer as possible."
            if q["id"] == "voice" and p["voice_id"]:
                q["why"] += f" Now: {p['voice_id']}."
        elif p and p["channel"]:
            q["why"] += f" Now: {p['channel']}."
        out.append(dict(q, n=len(out) + 1))
    return out


def message(c, p=None, given=()):
    """what the user reads"""
    key = pf.algrow()
    Q = questions(p, key, given)
    if p:
        out = [f"Here are the {len(Q)} questions about how I work for you, with your answers of now. Tell me only what should change, like this: {Q[0]['n']}A."]
    else:
        ask, link = [q for q in Q if q["options"]], any(not q["options"] for q in Q)
        out = [f"Welcome! {len(ask)} quick questions{' and one link' if link else ''} before we start. I ask only once, and you can change every answer later: just tell me.",
               f"Answer like this: {' '.join(str(q['n']) + q['recommended'] for q in ask)}{' and the link' if link else ''}. Or write \"defaults\"{' and the link' if link else ''}, and I take the recommended answers."]
    out += ["", computer.said(c)]
    if key:
        s = pf.algrow_state()
        out += ["Algrow is connected." if s["ok"] else f"Algrow is set up here, but gives no downloads right now: {s['why']}."]
    for q in Q:
        out += ["", f"**{q['n']}. {q['ask']}**"]
        for k, label, _ in q["options"]:
            mark = " (your answer now)" if q.get("now") == k else " (recommended)" if not p and q["recommended"] == k and q["id"] != "voice" else ""
            out.append(f"{k}. {label}{mark}")
        out.append(q["why"])
    return "\n".join(out)


def as_data(c, p=None, given=()):
    """the same for an app that shows its own form"""
    return dict(first_use=not p, computer=dict(ready=c["ready"], text=computer.said(c), install=c["fix"]), algrow_connected=pf.algrow() and pf.algrow_state()["ok"], text=message(c, p, given),
                questions=[dict(q, options=[dict(key=k, label=t, save=s) for k, t, s in q["options"]]) for q in questions(p, pf.algrow(), given)],
                save=f"{computer.script('onboard.py')} save", answers=p or None)


def block(c, p=None, given=()):
    """for the agent: what to ask, and how each answer is kept"""
    me, Q = computer.script("onboard.py"), questions(p, pf.algrow(), given)
    out = ["ASK THE USER NOW: this is the first use on this computer" if not p else "ASK THE USER: the first-use questions again, with the answers of now",
           "  Send the text between the lines as ONE message, in the user's own language, and wait for the answer. Leave out what they have already told you",
           "  (`onboard.py ask --given channel` prints it without that question). An app with choice buttons may show it as a form (`onboard.py ask --json`).",
           "-----", message(c, p, given), "-----",
           "THEN SAVE ALL ANSWERS WITH ONE COMMAND. Leave out what they did not answer: " + ("the recommended answer is taken. \"defaults\" = nothing after `save`." if not p else "it stays as it is."), f"  {me} save ..."]
    for q in Q:
        out.append(f"    {q['n']}  " + (" | ".join(f"{k} {s or '(nothing)'}" for k, _, s in q["options"]) or q["save"]))
    out += ["  And always --language \"LANGUAGE\": the one of their videos when they named it, else the one they write in. Films are long and wide (16:9, about 10 minutes, or as long as the script):",
            "  that is not asked. Another usual length, when they say one: --length 25min"]
    if any(q["id"] == "downloads" for q in Q) and not pf.algrow():
        out += ["  An Algrow download tool in your own tools counts as an Algrow account: leave question 1 out, save --downloads algrow, and use that tool.",
                "  Never ask for a key, a password or a proxy in the chat, never open or repeat the proxy file: only its path."]
    if any(q["id"] == "voice" for q in Q):
        out += [f"  Question about the voice, they want to hear some first: {host.VOICE_FIND}." if host.VOICE_FIND else
                f"  Question about the voice, they want to hear some first: {computer.script('voice.py')} find \"their words\" (or the voice list of your own tools), and send three with their links.",
                *([] if host.VOICE else ["  They use another service than Algrow: --voice-service NAME with the ID."])]
    if any(q["id"] == "channel" for q in Q):
        out += ["  No link in their answer: save the rest, and ask for it again in one line before a kit is started. A kit is always measured on a channel, never made from a description."]
    if c["fix"]:
        out += ["  Installs what is missing, after their answer (then open a new terminal, and `doctor.py` checks it for real):", f"    {c['fix']}"]
    if not p:
        out += ["  Nobody there (a scheduled or automatic run): do not wait. The recommended answers hold, the report says so, and the questions come again at the next start."]
    return "\n".join(out)


# ------------------------------------------------------------------------------------------------------------------ in one line
def line(p, job=None):
    """what holds, in one line. job: the answers the job keeps, when they are not those of now"""
    v = {**p, **(job or {})}
    down = {"algrow": "only through Algrow" + ("" if pf.algrow() else ", whose key is not on this computer yet"), "home": ("through Algrow first, else " if pf.algrow() else "") + "gently over the home connection",
            "proxies": "through Algrow first" if pf.algrow() else ""}[p["downloads"]]
    if p["proxies_file"]:
        down += (", then " if down else "") + "through the user's proxies" + ("" if pf.Path(p["proxies_file"]).is_file() else " (their file has gone: the home connection)")
    voice = "the user brings an mp3" if v["voice"] == "own" else "made from the script, " + (f"voice ID {v['voice_id']}" if v.get("voice_id") else "voice not chosen yet") + (f", with {v['voice_service']}" if v.get("voice_service") else "")
    return (f"downloads {down}; voice: {voice}; music: {dict(v, each='ask for each video').get(v['music'], v['music'])}; "
            f"{dict(light='as little of the computer as possible', normal='the computer stays usable', full='full power')[priority.power()]}; usual video: {pf.usual(v).replace(',', ', ')}" +
            (f"; style: {p['channel']}" if p["channel"] else ""))


def of_job(st):
    """what `run.py start` says about a new job"""
    me = computer.script("onboard.py")
    if pf.is_open(st):
        return f"Nobody is there to answer the first-use questions, so the recommended answers hold: {line(pf.assumed())}. Noted for the report; the questions come at the next start"
    return f"Setup of this computer: {line(pf.read() or pf.assumed(), st['profile'])}. What the user says for this video goes before it. To change it: {me} save --music no (any answer, alone)"


def still_open():
    return f"The first-use questions are not answered yet (music is one of them): {computer.script('onboard.py')} shows them. Until then the recommended answers hold"


def told(st):
    """for the report of a job that ran without answers"""
    return [f"First-use questions: nobody has answered them, so the recommended answers were used ({line(pf.assumed())}). Tell the user, and ask them now: {computer.script('onboard.py')}"] if pf.is_open(st) else []
