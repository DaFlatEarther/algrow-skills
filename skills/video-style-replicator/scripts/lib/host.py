"""host.py - the program this skill runs inside, when there is one (the Algrow app is). On its own the skill runs on a computer with a terminal and nobody else there: then nothing
below does anything, and this file is all there is to it.

A program that ships the skill with tools, a YouTube connection or an editor of its own REPLACES THIS ONE FILE with its own version: the same names, the same arguments. Nothing else
of the skill has to be changed for it, so a new version of the skill is taken over by copying it. Rules for whoever edits the skill:

- a name here is a promise: renaming one, or giving it other arguments, breaks the programs that fill it in. A new place that needs them gets a new name, and API goes up by one;
- what is called from here must stay right when it returns what this file returns."""
API = 1

# ---- what the program has done already
READY = False           # it has set up the tools: nothing is missing, nothing is to be installed by hand
ANSWERED = ()           # questions of the first use (first_use.ORDER) that it has answered itself: they are not asked
ALGROW = False          # it has its own connection to Algrow: no key is looked for, no home connection and no proxy is used

# ---- YouTube
YOUTUBE = False         # it answers for YouTube: nothing here may ask YouTube, its picture host or its pages directly
AT_ONCE = 1             # whole videos that come down side by side (lib/library.py)
NO_PLAYER = ""          # a script for every captured page, before its own scripts


def youtube(names):
    """names: globals() of yt_fast.py, after its last line. The program may put its own search, lookup, window ... in their place"""


def algrow(names):
    """names: globals() of algrow_api.py"""


def has_audio(video):
    """is there sound in this downloaded piece? None: find out"""


def subtitles(info, dest):
    """the subtitles of a video as [[start, end, text]] in the file dest -> were there any? None: fetch them"""


def caption_times(info, terms):
    """the seconds at which the subtitles say one of the terms. None: fetch them"""


def comments(video):
    """{title, comments: [...]} as yt-dlp lists them. None: fetch them"""


def ahead(jobs, folder, low=False):
    """a loop will ask for these one after the other: [(video, its length, start, seconds)]. The program may begin with all of them"""


def drop_ahead():
    """the loop has ended"""


def no_youtube(playwright):
    """called once for a Playwright (sync or async) before it starts a browser for captures"""


# ---- voices
VOICE = ""              # why voice.py does not speak here, in words for the agent; "" = it does
VOICE_TOOL = ""         # the line run.py says instead of `voice.py make`: with {script}, {voice} and {out}
VOICE_FIND = ""         # ... and instead of `voice.py find`


# ---- programs that go on between two commands (small servers, a browser kept open)
def owner():
    """who started this, to be asked at the start; given to gone()"""


def gone(who):
    """has that program quit? Then whatever works for it ends too"""
    return False


def end_with_it():
    """for a job in the background without a loop of its own"""


# ---- a film that is finished in the program's editor instead of by run.py film
EDITOR = False          # it is: nothing here films it


def paths(P):
    """run.py's P(st, key)"""
    return P


def steps(kind, steps, P):
    """the steps of run.py for kind film | drawn | other"""
    return steps


def film(film, say):
    """run.py film -> exit code; None: film it"""


def review(film, say):
    """run.py review of a film -> exit code; None: review the filmed film"""


def release(film, say, as_is, more):
    """run.py release -> exit code; None: release it"""


def line(film):
    """one line for run.py status about where the film stands; None: say it as usual"""


def stretch(project, a, b, name, ids):
    """film.py review A B: the command that films this stretch. None: from the camera that runs beside the writers"""


def no_export(project, span=None, drawn=False):
    """a render script is about to begin: sys.exit when a whole film is not to be rendered here. span: (from, to) of a stretch"""


def no_join(project, filmed):
    """cel.py and blox.py join their shots -> True: leave them as they are"""
    return False


def no_edl(places, seconds):
    """render_edl.py is about to begin"""


def creator(command):
    """creator.py is about to begin with this command: sys.exit when it is not for here"""
