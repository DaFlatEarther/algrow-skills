# The rules of a film

The only place where a rule is written. Other pages name it (`rule R39`). `scripts/lib/rulebook.py` reads this file: `run.py status` hands out the card of the open step (the `do` lines),
a check that stops says which rule it stands for, and the reviewer gets the `asked` questions. They hold for every scene of every style: the same few faults make a good film look careless.

- **when**: the steps at which somebody can act on it: plan material build sound look film review. A step holds 14 rules at most; who builds a scene also gets the `sound` ones.
- **measured**: what the checks print for it, exact names, or in quotes a piece of the line when a check prints no name. The name of a whole check (plan, kit, fingerprint) stands where most of its lines belong. `-`: no program sees it.
- **asked**: one question for somebody who sees one picture a second and knows nothing about how the film was made. R41 wants a yes, every other one a no. `-`: the measurement is enough.
- **do**: two sentences and 300 characters at most. **more**: how, exceptions, numbers.
- **drawn**: the `do` of a film whose pictures are made in code (drawn, blocks, cartoon 3D). `-`: not for such a film; `title | do` when the title does not fit either. Without this line the `do` holds for both.

A rule that is neither measured nor asked cannot be kept, so it is not written down (`testing/test_rulebook.py`).

## Meaning

### R41 One frame, one second
- when: plan material build look review
- measured: page-soft
- asked: You see ONE frame for one second: do you know what the sentence says?
- do: Somebody who sees one frame for one second knows what the sentence says, else it gets another real photo. A close-up is recognised without its label; a price or a name stands only at its own thing.
- drawn: Somebody who sees one frame for one second knows who is there, where they are and what happens to them. A close-up is recognised without its label; a price or a name stands only at its own thing.
- more: Cover the words and look at one frame. Replace a scan that cannot be read at film size and a picture that needs an explanation (a briefcase at the edge of the frame).
  The marked words of a page are measured (scene type "page"): letters of 16 px or more, the page enlarged 2 times at most.

### R5 Every picture has its reason
- when: plan review
- measured: linger "no time in the search" "another number on the screen"
- asked: Does a picture show another person, place, thing, time or number than the words said over it, or a number before it is said?
- do: A viewer who hears the line understands at once why this picture or this effect is there. A number on the screen is the one that is said, and stands there on its word, not before.
- more: A counter begins early enough to run and ends on the word. The source has another number than the script (53 % on the page, 50 % in the voice): another passage, or the user decides, because a viewer sees it.
  Holds for effects as well: what does it say about this line? What only resembles the line is wrong: this person, this year, this version. A picture leaves within 1 s after its phrase, unless the next line is about the same thing (`linger`).

### R12 A split phrase reads as one sentence
- when: look
- measured: phrase-order phrase-punctuation phrase-fragment
- asked: -
- do: A line spread over several texts stands in the voice's order from top to bottom, with one mark at the very end. No half phrase is left standing.

### R13 Show the thing
- when: plan
- measured: text-list "on a card, and the job has real pictures of"
- asked: -
- do: When a line names real things, show those things. A list of words is the last resort, for lines where the channel uses one.
- drawn: When a line names a thing, a place or a person, show it happening to somebody there. A list of words is the last resort, for lines where the channel uses one.
- more: A date, a number or a name looks best with the real thing it is about. `text-list` is a hint, not a stop. How the thing fills the frame: R37.

### R22 Every fact gets a scene of its own, nothing hangs
- when: plan build
- measured: -
- asked: Is a fact shown only as plain words on a card, or does a card hang on a cord or a peg?
- do: An article is read on its own full-frame page, an amount becomes things to count, a person fills the frame. No cord, peg or swing, and a line written on an object is sized from its measured width to end inside its box.
- drawn: Every fact gets a scene of its own in which somebody does something about it, and an amount becomes things to count. A line written on an object is sized from its measured width to end inside its box.
- more: The marker moves with the voice. An amount: one pile = 100 million, one figure = 50 people, a tower twice as high, a check written word by word. The next article gets another layout.
  Nothing hangs, is pegged, tilted (R39) or swings, even where the channel has such a scene: what looks cheap in the reference is done better here. What does hold something touches it: a string starts on the letter or the edge it is tied to.
  A line on a check, a form, a sign or a label ends before its rule, box or edge and never touches the box beside it: compute the size, do not pick it by eye.

## Whole and straight

### R39 Everything stands straight
- when: build look
- measured: tilted
- asked: Does anything that stands still lean?
- do: Texts, cards, labels, stickers, signs, papers and cut pictures at rest are not turned, also not inside their own file (0.5 degrees at most). That the channel tilts them is no reason.
- drawn: Lettering, signs, boards, papers and cards at rest are not turned, and a horizon is level. Bodies lean and hands hold things as the acting needs it.
- more: Free are arrows, what moves at that moment, and a real 3D camera. What its own photo, the water or a hand holds so says why (`in_place="why"` in the scene).
  Only the owner of the film can allow tilted cards, in their own words under "tilted" in RUN.json. Lines through or under words: R26.

### R6 Text is whole and finished
- when: build look
- measured: text-cut picture-text-cut cut-early text-cut-short late-text word-cut title_readability title_ocr_only title_passing read_time card_build text-ocr-miss text-unreadable text-at-edge text-pale "cut by the" "% from the" "is complete at" "the next scene ("
- asked: Is there a document or a small print nobody can read?
- do: No card, crop, frame or camera move cuts a word, two lines never touch, nothing runs across them, and a quote starts with its first word. What types, counts or is drawn is complete 0.5 s before the cut or before its card leaves; a sentence stays 0.3 s after its last spoken word.
- more: Captured pages count too. A letter that goes below its line (y, g, p) stays clear of the number under it: leave about a quarter of the big line's height.
  A phrase marked on a page is whole inside the frame at the camera's closest point, and no line of the page starts outside it: capture the page narrow, not desktop wide.
  Words at the edge of a camera move are either whole or out of the frame, never cut in half. A side by side video shows our clip to its end too.
  What cannot be read at film size: R41. The room inside a card: R10.

### R7 The subject is whole from the first frame to the last
- when: material build
- measured: reframe lead_in
- asked: Is a person or a thing cut off, half out of the frame or hard to find?
- do: The subject is centred, whole and visible from the first frame to the last. The cropped edge of a cut-out stays outside the frame for the whole move, or it gets another photo.
- drawn: Whoever the line is about is whole, seen at once and in the picture from the first frame to the last. Nothing covers a face, and no hand, hat or tool is cut off by the edge while it matters.
- more: A photo that is itself cropped (a machine without its feet, a person cut at the waist) shows that edge in the first or the last frame of a move: look at both. Cleaning cut-outs: R30.

### R1 Outlines and arrows touch what they show
- when: look
- measured: box-fit box-cut box-through-text box-undeclared box-missing arrow-short arrow-under arrow-undrawn arrow-target
- asked: -
- do: An outline follows its target on every side and crosses no words. An arrow lies above the card it points at, ends inside it close to the subject, and is complete before the cut.
- more: If not, the viewer cannot tell what is meant. Compute the box from the target's real bounds, one box per line of text, and declare what it surrounds (`boxes=[...]`). When it may start: R15. Its shape: R26.

### R2 Footage fills its frame
- when: material look
- measured: inset-gap inset-spill inset-aspect inset-fit inset-undeclared inset-unverified strip-fullframe edge_band edge_band_card edge_band_static edge_band_unconfirmed
- asked: -
- do: Footage in a frame covers its screen exactly and has its shape: no gap, no covered bezel. A vertical recording stands alone, as a floating screen or in a phone, never as a thin strip between two blurred copies of itself.
- drawn: -
- more: A vertical or letterboxed clip in a landscape screen looks pasted on. The strip between blurred copies is allowed only where the reference has it. Take the four corners from the photo's own screen, the bezel on top.

### R8 Labels stay until the cut
- when: look
- measured: label-leaves label-moving
- asked: -
- do: A label stays, still, until the cut, and nothing ever covers it or its box, also at the end of a camera move. A label on an object is centred on the face it is written on, measured.
- more: Nothing drops away while its picture remains. The box and the words of a label arrive together, and a name stands on or under its person: R26.

### R10 Cards keep a margin
- when: look
- measured: card-margin
- asked: -
- do: Text keeps a margin of about a third of its letter height to the left and the right edge of its card.

### R26 Highlights take the shape of the thing
- when: build
- measured: bar-tilted
- asked: Does a flat box lie round something that is not flat, or a marker beside its words?
- do: The thing itself lights up: a block its edges and faces, a tag filled with its own corners, a cut-out its outline. On a flat page one block lies exactly over the page's own words; a line through or under words is straight and as long as they are.
- drawn: The thing itself lights up: a country in its own border, a tag with its own corners, a person by the light on them. A line through or under words is straight and as long as they are.
- more: A block: its edges, its faces and the light it throws. A button or a rounded tag: filled, with its own corners. A flat rectangle round any of them looks cheap.
  Boxes with straight sides are for words on a flat page: same letters, size and line breaks, never the sentence typed again beside them.
  A label's box and words are uncovered together: an empty box is a fault. A name label is on or under its person.
  A line that crosses words out is parallel to them, through their middle, exactly as long as they are, never tilted. The same goes for underlines.

### R32 A guiding line is one light
- when: build
- measured: -
- asked: Does a line that leads from one thing to another break, stop short or run through words?
- do: A line that leads the eye starts on the thing it leaves and ends exactly on the thing it points to, with one width and one glow all along. It never crosses words.
- more: It is one continuous light. After a box it goes on in the same stroke. No step, gap or seam, no thinner line glued on, no end in the void, no flare past its target. `guide()` in `scenekit.py` draws it.

### R33 Flying things keep clear of words
- when: look
- measured: -
- asked: Does anything that flies (notes, sparks, paper) cross words, or do words lie over a face?
- do: Notes, sparks, paper and confetti never touch or cross the words. A clear zone lies round every text for as long as it is there.

## Time

### R38 Nothing flashes, nothing rattles
- when: plan build sound review
- measured: flash-picture sound-run "has something to read or a joke to get" "One sound for the whole move" "highlights, underlines or colour changes with a sound" "hits a minute, the channel" "the sounds rattle"
- asked: -
- do: A whole picture stands 0.8 s or more, 1.5 s with something to read, also inside a scene. Things that land in one go get one sound for the whole move, and a highlight or a number that changes colour is silent.
- more: A channel with shorter pictures sets its own times (its fingerprint, `pictures with words` in DNA.md). A montage says `montage` in the scene, a flash on purpose `designed="why"`.
  Sounds: never one for each thing; at most 3 hits inside 0.6 s and 5 inside 1.5 s, the mix thins the rest. The first highlight of a chapter or the punch line may have a sound.

### R3 A cut waits for the move
- when: look
- measured: short-shot short_shot unfinished-move "the minimum hold is"
- asked: -
- do: A cut comes after the move has settled. No shot is under the minimum hold, which is read from the reference's own shot lengths.
- more: The minimum hold is 0.6 s, less in a style that itself cuts faster. A shot that is short on purpose says `designed="why"`. How long a whole picture needs: R38.

### R4 No blink, no empty card
- when: film review
- measured: short-layer empty-card blink black-gap black_frame flash micro_shot stray_frame unplanned_cut cut_in_shot cut_timing cut_in_card "a stray shot on" "NOT LOADED"
- asked: Is a card, a screen or half the picture empty for a moment, or does a part of it vanish?
- do: Nothing disappears for a few frames, no card waits empty, and what belongs to a later moment stays hidden until then. A piece with a font or a picture missing is loaded again, never filmed.
- more: Look at the last half second of every scene: a picture that was not loaded in one render worker leaves a hole there. A clip window starts 3 frames after a cut of its source and ends 3 frames before the next one. A picture that flashes by inside a shot: R38.

### R34 A counting number changes on whole frames
- when: film
- measured: -
- asked: Is a number caught between two values, with ghost digits?
- do: A number that counts changes on whole frames only: with motion blur between two values it becomes ghost digits. `scenekit.py` does it by itself; a counter of your own must do the same.

## Real things

### R20 Real things, nothing made up
- when: plan material build look
- measured: filler no-source drawn copies only-drawn pack-has-it
- asked: Does anything look invented: a drawn object, a page, post, letter or screen nobody published, two people who never met?
- do: Never draw, generate or fake an object, a logo, a page, a post, a letter or a screen. No real one found: change what the shot shows, with the words, the place or another real thing of the story.
- drawn: True things, made new | People, places and things are made new in the channel's manner: that is the material here. What stands for something real (a flag, a map, a uniform, a date, a number) is looked up and right, with its source in FACTS.md.
- more: Placeholder text, a picture without a source and a drawing of a real thing stop the render; the other lines of `origin_check.py` are hints.
  Show the story's real logos, pages and clips rather than stand-ins. No blank box, generic diagram or key word over a blurred background fills a gap, one thing is never copied to fill the frame, and no quote is invented.
  Two real people are never put together in a call, a meeting or a talk that did not happen: show each alone, in real footage.
  People are never plain black silhouettes. A place is never a drawn section or schematic when real pictures of such a place exist: a corridor, a laboratory and a city from the air beat a diagram of a building. With no picture of the person, show the thing, the words or the place.
  A new effect starts from a real moment of the reference and keeps its look and how many things it shows; when the pack already has that moment, start from that device. Where the channel was lazy, keep its style and do better.
  A drawn window or a scene of pure type is fine when it is clean: do not redo a scene that already looks good.

### R37 Real picture first
- when: plan material build look
- measured: empty-share flat "the same kind of picture again and again" "made scenes do not say what they are made of" "no words of the channel's DNA.md" "but their own words put them on a flat ground" empty_pct empty_fifth_pct one_colour_pct
- asked: -
- do: The thing, the place or the person fills the frame; paper, prices, signs and messages live in that picture: held, printed, stuck on, standing there. Slips, pages and white grounds get the channel's own share, never more.
- drawn: People and places first | The place and the people carry the picture. Signs, lists, charts and white grounds get the channel's own share, never more.
- more: A made scene says in the plan what it is made of (`"materials": "photos"`, in the words of DNA.md). How long something to read stands: R38.
  Before the render ten pictures of the channel lie beside ten of the film (`stills_check.py empty PROJECT --beside VIDEO`), and the difference is said in one line.
  Sort, never redo everything: a well made calculator, form or bill to which something happens stays; only words, prices or slips on an empty ground change. After a correction old and new lie side by side, scene by scene, and the better one stays.

### R9 Logos are the real mark
- when: material
- measured: -
- asked: Is a logo blurred, badly cut out or covered by something?
- do: A logo is the clean official mark on a clean ground, with nothing across it. A headline or a paper of a named outlet or firm carries its logo, cut from the head of the captured page, not its typed name.
- drawn: -

### R24 One source, one place
- when: material
- measured: same-picture source_repeat source_often "the same picture (" "moments close to each other" "one video in several scenes" "the same seconds of" "(one source, one place;"
- asked: -
- do: A clip or a photo is used in one scene of the film, counted by the address of the video, not by the file name. Two moments of one clip back to back in the same scene are fine.
- drawn: -
- more: Two files cut from one interview are one source; the same trading floor in three chapters is a fault. A wall of documents is made of really different documents, never one copied.
  Spread the sourced files over the scenes at the plan. The picture of the opening may come back once, at the very end. A return to a person on purpose, with another moment and another framing, says `"again": "why"` in the plan.

### R30 Clean pictures
- when: material
- measured: cut-flat cut-foot halo halo_own_colour crumbs ghost smear small soft blocky mirrored broken box_candidate asset
- asked: -
- do: A cut-out is whole, without a straight crop, a halo or bits of the old background, sharp and large enough for its place. A dirty picture is cleaned or replaced, never hidden behind an effect.
- drawn: -
- more: A machine, a building or a person cut in a straight line stands on the edge of the frame there, or is replaced by a whole one. A missing part is never painted in or copied on, not even the foot of a chair.
  A photo too narrow for the frame is shown larger, or lies on its own soft copy; it never goes on as its own mirror picture: the seam shows.

### R43 Nothing of the channel itself
- when: material
- measured: -
- asked: Do you see the channel's own name or picture, or somebody else's logo, caption, button or advert in a clip or on a page?
- do: No footage, sound, artwork, logo or name of the channel enters the film. It is there to be measured and stays on the reference side of private comparisons.
- drawn: No person, drawing, sound, artwork, logo or name of the channel enters the film. Its manner is measured, its people and places are not taken over.

### R46 Clean sources
- when: material
- measured: "refused by rule"
- asked: -
- do: Every file has its source and its licence on record. No cookies, logins or ways round a site's access control, and nothing from Pexels, Pixabay or Dailymotion.
- more: Whether unlicensed footage of the subject is fair use is decided by the owner of the film. Credits stand in the description: R42.

## The kit and the channel

### R11 No weak effect
- when: look review
- measured: -
- asked: Does a scene look cheaper or less finished than the others?
- do: Next to the reference, nobody would call the effect sloppy. If one honest rework does not get it there, use another device.

### R19 Few dark cards, long places
- when: plan
- measured: "nearly black text cards in the minute" "three black text cards in a row" "the plan changes place" "an empty dark screen for" dark_pct white_pct coloured_pct red_pct orange_pct green_pct blue_pct purple_pct black_time_pct worlds_per_min long_world_pct fingerprint
- asked: -
- do: At most two nearly black text cards a minute, none for a date or a place that has real footage. Neighbouring lines share one place as long as on the channel, things arrive in it, and no composition comes back in the next two scenes.
- drawn: Long places | Neighbouring lines share one place as long as on the channel, things arrive in it, and no composition comes back in the next two scenes. A nearly black card only where the channel has one.
- more: Not a new picture for every half sentence. A logo alone on a plain ground lasts 1.5 s at most, an empty board or screen 0.3 s.
  No green, beige or decorative paper grounds; dark fills are desaturated.

### R21 The same materials as the channel
- when: plan
- measured: plan materials "the channel never uses it" "built places" "built with a 3D engine" "but the finished page holds neither" "no materials written for" "% of the film, the channel" "give plain scenes back to real pictures" "far from the channel:"
- asked: -
- do: The film is made of what the channel is made of, in the same shares: footage, photos and cut-outs, typed pages, sentences, built places. 3D only when the channel is made in 3D: that a tool exists is no reason to use it.
- drawn: The same shots as the channel | The film shows the kinds of shots the channel shows, in the same shares: places, two people talking, crowds, maps, boards, close-ups.
- more: `materials_check.py` says it before anything is built. A faceless channel that lives on footage, articles and cut-outs gets no 3D sets, no modelled objects, no Three.js and no Blender, even when a line would make a nice 3D scene.
  A small object with some depth (boxes with a brand logo, a sign, a stack of cards) is fine when it is clean and could be on the channel; refused is a whole scene built in 3D where the channel would show footage, an article or a person.
  A drawn channel gets drawings and nothing else, and 3D sets only when its DNA.md has `- 3d: NN %`; R13, R20 and R29 then speak of its kit and its own people.

### R29 Nothing outside the kit
- when: build look
- measured: kit "is not an effect of the kit" "drawn from nothing" "outside the kit:" "derived without its line" "derived device without its beat" "called plain footage, and there is no" "than every effect of the kit" "the reviewer saw that it is not from the channel" "no reference moment"
- asked: -
- do: Every scene is a device of the kit, plain footage, or a remix of two or three devices that starts from their code. No font, colour, card or move that the kit does not have, and text exactly as the kit writes it.
- drawn: Every scene is built from the cast, the places and the calls of the engine named in DNA.md. No font, colour, line width, shadow or move that the channel does not have.
- more: Text on a new effect has the kit's colour, weight, glow and bar, never a new gradient or grey. A fresh reviewer must fail to pick a remix out among real devices.
  How: "A line no device fits" in `steps/2-plan.md`, and `references/remix.md`.

### R35 The channel's pace and its running object
- when: plan review
- measured: "pictures a minute, the channel shows" "hang on one running object" "the running object stays away" "the running object comes back unchanged" "the channel's pace (" "rhythm: the lengths of the shots" cuts_per_min shot_spread
- asked: -
- do: As many pictures a minute as the channel, each on its word, and as uneven: quick rows, then a scene that stands. The running object (DNA.md's, or this film's own) is there from the first seconds to the end, changed every time.
- more: 15 % either way in the finished film. Uneven: a row is 3 to 6 pictures of 0.8 to 1.3 s where the voice lists things; a standing scene is 6 to 12 s in one place with something happening every 2 s. A shot that holds several pictures says so in the plan (`"pictures": 4`), a shot with the running object says its state (`"running": "..."`).

### R36 New ideas in the style
- when: plan
- measured: "every scene is an effect of the kit" "is the least: which lines have a gag"
- asked: -
- do: About two scenes a minute are ideas the channel never had, born from this script (`"new_effect"` in the plan), in the kit's own type, colours, light and pace. The channel's own jokes and lines are never told again.
- drawn: The jokes and picture ideas are born from this script, about two a minute that the channel never had. Its own jokes, lines and people are never told again.
- more: A film made only of the kit's effects is a copy with another subject. A viewer should think: this is their next video, and I have never seen this one.

### R42 The channel decides, not taste
- when: plan
- measured: device_repeat device_often entrance_variety "twice in a row (after" "(variety: no device again within" "variety: only" "is blocked (" "the reference does"
- asked: -
- do: What the channel does, do at its rate: circles, stickers, boxes round text, long holds. What it never does, leave out; credits stand in the description, never on screen, and no entrance or device repeats until it is noticeable.
- more: The measured reference decides, with three exceptions that hold everywhere: the credits, the entrances and devices that repeat, and R39 (nothing at rest is tilted).

## Movement and light

### R17 One camera direction, one curve
- when: build review
- measured: zoom-yoyo camera-stop move_judder move_judder_card move_hitch_minor creep_jitter creep_jitter_soft
- asked: -
- do: A move goes in or out, on one curve, never stops and arrives on something (0.35 s of empty ground at most); between in and out it holds a second. It is centred on an opening well before it passes, and what it passes fades out just before it is wider than the frame.
- more: In and straight out again looks like a mistake. Two eased moves in a row, each stopping at its key, look like a stutter, worst when the camera flies through something; it glides on after.
  A huge letter close to the lens gets jagged and loses pieces, so it fades before.

### R15 A pointer waits for its target
- when: build review
- measured: box-early box-uneven box-off-frame strip-overflow
- asked: -
- do: A pointing box or arrow starts only when its target is whole, on screen and still, and keeps the same margin on every side to the end. A strip or card painted behind text is always wider than its text.

### R23 Clean light, clean layers
- when: build review
- measured: sudden-dark old-picture white-flash "no light goes out"
- asked: -
- do: A picture arrives dark already, or stays clear 1.3 s and dims over 0.8 s or more; bad news never switches a light off. A shot lasts until the next one is fully in, so no older layer shows in the fade.
- more: A picture never goes dark right after it arrives. Bad news is told by the words, the picture and the sound, never by a lamp that goes out or flickers over the scene.
  A banner or a channel logo is cropped out of the source, not hidden under a strip that fades before the clip does.
  A light leak or a flash never makes the whole frame white, not for one frame.

### R16 One steady ground
- when: film review
- measured: ground-shift black-level grade_pop
- asked: -
- do: One black for the whole film (pure #000 unless the reference measures otherwise), cards and gaps included. The ground keeps it, or its white, while the camera moves, blurs or changes scene.
- drawn: The ground, the light and the paper of a place stay the same from scene to scene, also while the camera moves.
- more: SVG blur filters need `color-interpolation-filters="sRGB"`, or dark grounds go darker during every fast move.

### R40 Fine lines never flicker
- when: material review
- measured: shimmer
- asked: -
- do: An engraving, a banknote, a map, a barcode or small print gets its size in the film first and is calmed before a camera moves over it (`lib/calm.py`).
- drawn: -
- more: The kit's `cropped()` and `cutout()` do it by themselves.

### R25 Transitions are camera moves on both sides
- when: plan film review
- measured: -
- asked: At a change of scene, do you see two readable pictures at once?
- do: The old picture is already flying when the new one takes over, with the same move and true motion blur. A plain dissolve, or a plain cut between two designed scenes, only where the channel has one; two scenes in one place are one flight.
- drawn: Scenes change as on the channel | Scenes change as they do on the channel, at its rate: a plain cut where it cuts, a move or a wipe on both sides where it has one. Two scenes in one place are one flight.
- more: Never two readable pictures at once, and no visible device (torn hole, burn) more than twice a film. Two scenes on the same map or in the same place are one flight, never a cut.
  `transitions_find.py` on the reference first, `transitions_pairs.py` before rendering, `motion_blur.py` for the blur. `arrive="slide u"` in the shot book does both sides. How: `references/transitions.md`. Chapter cards: R18.

### R18 A chapter card is never cut to
- when: film review
- measured: abrupt-end
- asked: -
- do: The last picture recedes, dims and blurs, and the chapter card lights up over it. The card dims its mark before its title comes, and never shows both bright.
- drawn: Chapters begin as on the channel | A chapter begins the way it does on the channel: its card, its map or its place, with the same change of scene. A channel without chapter cards gets none.

### R45 The film runs whole
- when: film review
- measured: loop freeze short_freeze freezedetect frozen source_window shape flat_slab gpu-filter filter-to-check flat_to_look_at not-measured CRASHED other "backdrop-filter" "renders frozen" "a full-frame vignette" "gap/overlap" "shots end at" "entry without" "film seconds, not shot seconds" "gsap.min.js missing" "no still of it near" book rules motion picture pairs gate
- asked: -
- do: No clip runs out, stands still or starts again while it is on screen, and no filter leaves a slab over the picture. Repair the scene or take a longer window, then film that piece again.
- drawn: -
- more: A page that cannot be measured counts as a fault: nothing is known about it. Vignette and grain are laid over the whole film at the end, never in a page, and no page uses `backdrop-filter`. `qa_gate.py doctor` names the cause of a black or frozen moment.

## Sound

### R27 The voice on top
- when: sound film
- measured: "over a word" "under speech" "in a pause" "too loud by itself" "covers the voice" voice_level music_level music_level_est sfx_level sfx_near_voice
- asked: -
- do: The voice is clearly louder than music and effects together, at every moment, checked before the render. The real sound of a clip may stay when it helps the picture: 20 dB under the voice, below the effects, faded in and out.
- drawn: The voice is clearly louder than music and effects together, at every moment, checked before the render.
- more: `mix_audio.py check` says where and by how much. The real sound of a clip: a shop, a street, a crowd.

### R28 Music that carries
- when: sound
- measured: "holes:" "a drone" "dB too quiet" "than the channel (" music_drift music_quiet sound-far "pieces of music:" "dead stops:" "dead air:"
- asked: -
- do: Music comes, stops and stays away as on the channel (`## Sound` in the kit's DNA.md): where the channel cuts it dead on the word that turns, so does the film, and nothing sounds after the stop. A bed that never stops has no holes, no drone where the channel has a beat, and the channel's own tone.
- more: Among the `--music` of the mix `stop@` cuts dead and `silence@` fades; only a gap that nobody planned counts as a hole. How to plan it: `references/sound-design.md`. `mix_audio.py music TRACK --ref VIDEO` measures a track beside the channel's before it is chosen.

### R31 Soft, varied sounds that say what the eye sees
- when: sound
- measured: cue-lost "less than 8 whooshes ago" "recording(s), it needs" "does something break in the picture there" "other recordings, or silence"
- asked: -
- do: A sound says what the eye sees: paper for paper, a switch for a lamp, glass only when glass breaks. The same whoosh waits 8 whooshes, every hit has several recordings, and the loudest effect stays 12 dB under the voice.
- more: No click at its start, no shrill top. A film with few words is no reason to go louder. A pen stroke is for crossing out words on paper; no crack, shatter or glitch on a mark, a label or a word.
  A line, a border or an outline of light gets one low swell that is loudest when it is complete, or silence: never a pen, a scratch or a hiss. Runs of hits and silent highlights: R38. `sfx_vary.py` gives every cue its own recording.

### R44 Recorded sound only
- when: sound
- measured: "has no row (file, credit, source, license)" "missing recorded effects"
- asked: -
- do: No sound effect or music made by code: use credited recordings, or leave the sound out. Code may trim, place and mix them.
- more: `references/recorded-audio.md`.

## The end

### R14 The film ends on purpose
- when: plan film
- measured: "ending: the last word ends at"
- asked: -
- do: The last line lands, its picture holds as long as on the channel (1.5 s when not measured), the music resolves, then the fade. Build it from how the reference ends its own videos, never a cut right after the last word.
- more: A subscribe word, an end card, a last image: what the reference does.
