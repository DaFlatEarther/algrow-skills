# A line no device fits: the remix (rule R29)

First the kit again: another device, plain footage of the subject, or two devices one after the other. When none of them carries the line, remix, never draw from nothing.
`S="<skill_dir>/scripts"`, from the film's job folder.

1. **Choose two or three parents** on the sheet of the kit (`python "$S"/kit_check.py sheet style` writes `style/kit_sheet.jpg`), close to what the line has
   to do. The first is the main one: ground, light, type, depth. The second is how the thing is shown, the third how it moves. Not three that look alike.
2. **Open their brief**, and read it before you write any code:
   ```bash
   python "$S"/kit_check.py brief style build/remix/s021 D04 D13 --line "the words of the line"
   ```
   It holds their pictures (`parents.jpg`: start, middle, end), their code, the fonts, palette and type of the kit, and what to respect.
3. **Copy the code of the main parent and change it.** Keep the ground, the light, the type, the depth, the way things enter and the finish.
   Change only what the line needs: what is shown, how many, in which order. Nothing that the kit does not have: no other font, colour,
   card shape, shadow or ease. Text on a new effect is written exactly as the kit writes it (colour, weight, glow, bar). Show as many things as the parents do: a remix is usually too empty, not too full.
4. **Look at its still beside `parents.jpg`.** Would you believe the four pictures come from one video? If you hesitate, name what differs and fix it.
5. In the shot: `device_source="derived"`, `derived_beat="<the line>"`, `derived_like=["D04", "D13"]` (a scene made with `scenekit.py`: `s.save(like=["D04", "D13"])`). Before the render, somebody who built nothing
   must fail to pick it out among real devices:
   ```bash
   python "$S"/kit_check.py check project --style style --stills project/stills     # -> review/kit_blind_*.jpg: each remix among real effects, without names
   python "$S"/kit_check.py judge project                                           # after the answers
   ```
   The reviewer gets the sheets and one question: "Every picture should come from the same channel. Which one does not, and what gives it away? One number, or none." Do not say that something is new. The answers go into `review/KITBLIND.md` (`- sheet 1: 4 | flat white ground, thin letters`).
   A remix that was picked out gets what was named repaired, once, and one new sheet.
6. Keep it: `run.py more --dir KIT --effects F2:d07` (made in film 2 for its shot d07) takes it into the kit after the same proof and a blind review, so that the next film has it.

A new effect that is asked for outside a film ("add one that ...", "I like this one on that channel") goes the road of [new effects](new-effects.md).

Remix when a line needs it, not to add variety.
