# Scoring a hook

Score every hook on five properties, 0-100 each. The verdict is **60% the mean plus 40% the weakest one**,
rounded. The weakest-link weight is deliberate: a hook with four strong properties and one dead one leaks at the
dead one, and averaging hides that.

What it can and can't tell you: measured against 74 real short-form hooks (the first 15 seconds of
auto-captions, the top 8 and bottom 8 by views across five channels), this separates deliberately bad hooks from
real ones well, and separates a creator's own hits from their own misses barely at all. A low score is a reason
to look again; a high score is never a promise.

## The five properties
Count words as the lower-case runs of letters, digits, `'`, `%`, `$` and `.`.

- **SPECIFICITY** = 34 + 22 per concrete figure − 16 per vague word − 5 per filler word, plus 6 per capitalised
  word that isn't the first word (named things), that bonus capped at 18. Clamp 0-100.
  - concrete figure: a number (with %, k, m, x, s, h after it or not), a `$` amount, or a number + second /
    minute / hour / day / week / month / year.
  - vague: amazing, incredible, insane, crazy, huge, massive, game, changer, secret, powerful, ultimate, best,
    revolutionary, mind, blowing, unbelievable.
  - filler: basically, actually, literally, just, really, very, so, kind, sort, like, guys, hey, welcome,
    today, video, subscribe, channel.
- **ADDRESS** = 26 + 20 per "you / your / you're / yourself", + 30 if one is in the first six words. Clamp.
- **STAKES** = 22 + 26 per stake word, + 14 if there is a concrete figure. Stake words: lose, lost, wasting,
  waste, quit, fail, broke, cost, risk, before, stop, never, die, dying, dead. Clamp.
- **CURIOSITY** = 24 + 17 per gap word, + 18 if it ends with "?", − 18 if it answers itself ("because",
  "so that", "which means"). Gap words: why, how, what, which, until, before, but, nobody, almost, except,
  reason, actually. Clamp.
- **BREVITY** by word count: 9-24 words = 100 (the band a spoken hook lands in at ~150 wpm inside 10 seconds);
  under 9 = 100 − 11 per missing word (never below 30); over 24 = 100 − 7 per extra word (never below 10).

## The verdict and the bands
- **72+ STRONG**, **55-71 WORKABLE**, **under 55 WEAK**.
- Name the formula it matches (hooks.md, "Sounds like"). No formula matched usually means it is a summary, not a
  hook.
- Name the weakest property and its fix:
  - SPECIFICITY: swap one adjective for a number, a name or a date
  - ADDRESS: say "you" in the first six words
  - STAKES: name what it costs them to keep doing it the current way
  - CURIOSITY: cut the half of the sentence that answers itself
  - BREVITY: 9 to 24 words. Read it out loud and stop where you run out of breath

## The panel to show
```
  <the hook>
    SPECIFICITY  56
    ADDRESS      76
    STAKES       48
    CURIOSITY    58
    BREVITY     100
    VERDICT      57  WORKABLE
    formula      The Mistake
    weakest      STAKES - name what it costs them to keep doing it the current way
```
With several hooks, rank them by verdict and name the winner.
