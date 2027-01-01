#!/usr/bin/env python3
"""onboard.py - the first use on this computer: a few easy questions, asked once, and the answers every later job starts with.

    python onboard.py                    first use: the message for the user, and how to save the answers. Later: the answers that hold, in one line
    python onboard.py save ANSWERS       keeps the answers (without any: the recommended ones). Later the same command changes one answer: `save --music no`
    python onboard.py ask [--json]       the questions again, with the answers of now; --json for an app that shows its own form
      --given channel video ...          leaves out what the user has already said (downloads voice music power video channel)

  --downloads algrow|proxies|home   --proxies-file PATH      Algrow goes first whenever its key is on this computer; home: their own connection may be used too; algrow: only Algrow
  --voice-id ID | --voice own       a voice ID: voice-overs are made from the script (voice.py, or a voice tool of yours); own: the user brings an mp3. --voice-service NAME: not Algrow
  --music yes|no|each               run.py music changes it for one kit or one film
  --power usable|full|light         for good; `lib/priority.py power light|normal|full` changes it for 12 hours
  --length 10min   --language English   --channel LINK|none

The answers are in one small file in the user's home folder (.video-style-replicator.json), not in the skill: an update keeps them. It never holds a key or a
proxy, only the path of the proxy file. A job that runs keeps its music, voice and shape; downloads and power change at once.
Nobody there: nothing waits for an answer. `run.py start --unattended` (or VSR_UNATTENDED=1) goes on with the recommended answers and says so."""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))
import argparse
import json
import sys

import computer
import first_use
import host
import priority
import profile_file as pf


def save(a):
    old = pf.read()
    new = {k: getattr(a, k) for k in pf.DEFAULTS if getattr(a, k) is not None}
    try:
        p = pf.change(old, new)
    except ValueError as e:
        sys.exit(f"Nothing was saved: {e}.")
    voice = p["voice_id"] if new.get("voice_id") else ""
    try:
        pf.write(p)
        if a.power:
            priority.POWER_FILE.unlink(missing_ok=True)          # the 12-hour switch: the newest word of the user counts
    except OSError as e:
        sys.exit(f"The answers could not be saved in {pf.path()} ({e.strerror or e}). The recommended answers hold until then.")
    print(f"Saved ({'first use is done' if not old else 'changed'}): {first_use.line(p)}.")
    if new.get("proxies_file"):
        n = pf.proxies_in(p["proxies_file"])[1]
        print(f"The proxy file holds {n} {'proxy' if n == 1 else 'proxies'}. Only its path was saved.")
    if p["downloads"] == "algrow" and not pf.algrow():
        print("No Algrow key on this computer yet, and nothing goes over the home connection without a yes (`save --downloads home`). An Algrow tool among your own tools works at once. "
              "Else the user sets the key themselves, as ALGROW_API_KEY in the settings of this computer (never in the chat), and opens the app again.")
    elif p["downloads"] != "proxies" and pf.algrow() and not pf.algrow_state()["ok"]:
        print(f"Tell the user: Algrow gives no downloads right now, {pf.algrow_state()['why']}. " + ("Until then nothing is downloaded from YouTube." if p["downloads"] == "algrow" else "Until then I download slowly over their own connection."))
    if voice and pf.algrow() and not host.VOICE:
        import voice_over
        try:
            known = voice_over.Service(pf._key()).who(voice)[1]
            print(f"The voice: {known.get('name') or voice}. Tell the user the name, so that they see it is the right one." if known else
                  "Algrow does not list this voice ID. It can still speak when it is a voice of the user's own; `voice.py make SCRIPT --try` shows it for a cent, before a whole script is paid.")
        except voice_over.No as e:
            print(f"The voice ID could not be checked: {e}.")
    if a.format == "9:16":
        print("Upright film: another way of building (references/other-routes.md). Tell the user at the start of the job that effects made for wide films are adapted first.")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage="onboard.py [ask [--json] | save ANSWERS]")
    sub = ap.add_subparsers(dest="cmd")
    q = sub.add_parser("ask")
    q.add_argument("--json", action="store_true")
    q.add_argument("--given", nargs="+", default=[], choices=first_use.ORDER)
    s = sub.add_parser("save", allow_abbrev=False)
    for k in pf.DEFAULTS:
        s.add_argument("--" + k.replace("_", "-"), choices=pf.CHOICES.get(k))
    a = ap.parse_args()
    if a.cmd == "save":
        return save(a)
    p = pf.read()
    if a.cmd == "ask" and a.json:
        return print(json.dumps(first_use.as_data(computer.look(), p, a.given), indent=1, ensure_ascii=False))
    if a.cmd == "ask" or not p:
        return print(first_use.block(computer.look(), p, a.given if a.cmd else ()))
    print(f"Setup of this computer: {first_use.line(p)}.\nTo change one answer: {computer.script('onboard.py')} save --music no. All questions again: {computer.script('onboard.py')} ask")


if __name__ == "__main__":
    main()
