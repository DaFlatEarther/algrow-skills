# Common ground: what the videos of a channel share

Open this for `## Common ground` of `DNA.md`. One video shows its subject, several show the maker. Commands from the pack's folder, `S="<skill_dir>/scripts"`.

## 1. Which videos

6 to 12 whole ones with the look you copy, **its newest two and its oldest two among them**; small copies (360 lines) are enough. `channel start` brings six and measures them by itself (`reap/common/`, its words: `reap/common.log`). More: `channel start --out reap --more 4`, then

```bash
python "$S"/analyze.py common measure --out reap                 # or the files by name, oldest first. A minute for 5 minutes of video, three side by side; what was read is kept
```

With fewer than six say so in the section: a habit and a chance look alike. Without dates name the files, oldest first.

## 2. What is said against what is shown

One agent reads one video, two videos whole, of the others a minute from the start and one from the middle:

```bash
python "$S"/analyze.py common pairs NAME 0-60 300-360 --out reap
```

It draws strips (red time = the picture changed, #12 = phrase 12 begins here) and lists the phrases. Read the strips, never the text alone, and write `reap/common/NAME.rows`, one line a phrase:

`number | what the words do | what is seen | what it shows | the word it hangs on, or - | what changes | who carries the smile, or - | 1 when the picture tells more than the voice`

- What the words do: `N` name a thing, `#` a number, `C` a comparison, `L` a claim, `A` an aside, `S` a set-up, `P` a punch line, `B` a bridge.
- What it shows: `W` this very word, `X` an example, `R` the result or the proof, `V` a comparison of sizes, `J` a joke as answer, `K` the opposite of the words, `M` a figure of speech taken literally, `O` nothing new.
- The smile: `w` words, `p` picture, `s` sound, `0` the pause.

## 3. The page

`analyze.py common page --out reap --style style` writes the spreads into `DNA.md`. Then answer under `### In words`, each line with numbers or seconds, never "often":

1. Which phrases have nothing to show, how long are they, what stands there?
2. Which thing stands for a word nobody can photograph?
3. Beside what does a number become large or small, or is it only a figure?
4. What does the picture tell that the voice leaves out: names, years, places, prices?
5. When does the picture not obey the words, and does the voice notice?
6. One story: when is the thing named, how many facts, at which share of its length does it turn, on what does it end?
7. What moves in the very first picture? When comes the one that holds the film together? What is different each time it returns, how does the camera leave it?
8. How does a text arrive, before or after its word, and what does it look like one second later?
9. Which events have a sound, which never? Which recording is always the same? On which words does the music stop?
10. What does this channel never do? Look for it in all videos before you write it down.

What a channel does not have (jokes, numbers, a running object) is written as "none", and no film adds it.

## How to judge

- **9 of 10 videos: common. Half: often. One or two: leave it out.** The program does this for the numbers; do the same for the lines in words.
- **A spread, never one number.** A rule tighter than the channel's own spread is wrong, and so is the middle as a target.
- **Two groups with nothing between them** are a change of manner: only the newer group counts, never the average of both. A number that jumps from video to video belongs to the subject.
- The same number for ANY word stands beside "phrases that begin with something new": where something changes every second, everything seems on time.
- **Long stops of the voice** (0.8 s and more) are editing on some channels: for a laugh, or to show something. Most have none, and then our voice gets none.
- Before a habit becomes a line, ask what the viewer gains by it. No answer: it is a habit, not a line.
- Not to be trusted alone: texts (signs in photos are read too), places that come back (seen closer they count as another place), things that light up (a strong colour in real footage counts too).

## What a film does with it

- The writers read the section with `DNA.md`. The script takes from it the length of phrases, the facts that are left to the picture, where a story turns; the plan takes what a phrase gets to see, inside the spreads, never a long row of one kind.
- `mix` says the sounds a minute part by part beside the channel's.
- `run.py review` reads the finished film with the same program: **one or two numbers outside are fine. From three on it prints a REMARK**, the largest gap first. Nothing is stopped by it. Take the first two or three lines and ask whether the story wants it so; if not, they are what makes the film feel like another channel. By hand: `analyze.py common film FILM --style style --words build/words.json`.
