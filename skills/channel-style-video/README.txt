VIDEO MAKER - a new video in any YouTube channel's editing style
==================================================================

You give: a YouTube channel (or "find me a good channel about ...") + a topic, OR your own script, OR your own
voice recording. The assistant studies 4 of that channel's videos, learns how they are edited, makes YOUR video in that
style, checks it, has a second AI review it, fixes what's wrong and puts the finished MP4 on your Desktop with a notes
file. You don't need to know any editing or any commands.

WHAT YOU NEED
  - A Mac (M1-M4), ~8 GB free space, internet
  - Antigravity, with the assistant signed in (the Claude Code panel with your Claude Max plan works best)
  - Your Algrow account + API key (for the voice-over)
  - Strongly recommended: a FREE Pexels key (pexels.com/api -> sign up -> copy "Your API key"; no card, no cost).
    Many channels use stock video; without it those styles can only be copied with photos.
  - Optional: a ChatGPT Plus plan - it double-checks every video before you get it (no extra key needed).

INSTALL (one time, 15-25 minutes)
  1. Unzip this folder (e.g. in Downloads).
  2. Open the Terminal app. Type  bash  and a space, drag the file install.sh into the window, press Enter.
  3. When it asks:  paste your Algrow API key -> Enter.  "Sign in to ChatGPT?" -> type y (a browser opens, log in).
     Pexels / Pixabay keys -> paste them, or just press Enter.
  4. When you see "All set", quit Antigravity completely and open it again.
  5. In Antigravity: File -> Open Folder -> Desktop -> "Channel Style Videos" -> Open.
     Always work in this folder.

MAKE A VIDEO - just type in the chat panel, in your own words. Examples:
  make a video like https://www.youtube.com/@SomeChannel about the rise and fall of Quibi
  same style as this channel https://www.youtube.com/watch?v=XXXX - topic: why Blockbuster died, 10 min
  make a video in this channel's style https://www.youtube.com/@SomeChannel  here is my script: <paste your script>
  edit my voiceover /Users/you/Downloads/voice.mp3 like this channel https://www.youtube.com/@SomeChannel
  find a good faceless channel about true crime and make me a video about <topic> in its style
  You can add wishes: "female voice", "no captions", "darker music", "5 minutes".

  The assistant may ask ONE question first, tells you how long it will take, then works on its own.
  The first video for a new channel takes longest (it studies the channel). The next ones for that channel are faster.

WHILE IT WORKS
  - If Antigravity shows a button to run a command or allow an action, click Run / Accept / Allow.
    (You can turn on automatic running of terminal commands for the agent in Antigravity's settings so it stops asking.)
  - Ask any time:  status   or   is it done?
  - If you closed the chat or the Mac slept, open a new chat in the same folder and type:  continue

WHEN IT'S DONE
  - On your Desktop: "<title>.mp4" and "<title> - notes.txt". The notes say what was copied from the channel, anything
    that couldn't be copied, and the credits text to paste into your YouTube description.
  - Want a change? Just say it, e.g. "make the music quieter" or "use a different picture at 1:20". You get a v2 file.

GOOD TO KNOW
  - It copies the channel's EDITING STYLE, not its content: your own script, voice, pictures and licensed music.
  - Some styles can't be copied (a person talking on camera, hand-drawn or 3D animation). It tells you at the start and
    offers the closest version instead of making something bad.
  - Voice-overs use your Algrow characters. Music is Kevin MacLeod (free with the credit line in your description).
    Real-world footage can still get a copyright claim on YouTube; the notes list what was used.
  - Something went wrong during install? Run install.sh again - it's safe.
