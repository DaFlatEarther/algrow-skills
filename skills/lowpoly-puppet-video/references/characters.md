# Characters

Every character is one look of the same parametric rig (`vendor/roverArt.js`): a big round head with large eyes,
a rounded torso card, short legs, mitten hands. The rig is never edited; looks are data in `PROJECT/looks.js`.
Keeping everyone on one rig is what makes a cast read as one world, so do not draw a character from scratch.

## The look spec

```js
export const LOOKS = {
  king: { skin: '#e6b99a', hair: '#7a6a62', hairStyle: 'balding', beard: '#8a7a70', beardK: 0.6,
          hat: { kind: 'crown', gold: '#d6a93a', velvet: '#7a1e2a' }, outfit: 'tunic', top: '#6a2030', trim: '#d6a93a',
          belt: '#3a2418', cape: '#4a1a5a', pants: '#3a2a30', boots: '#2a1a14', iris: '#5a6a8a' },
};
```

| key | values |
|---|---|
| `skin` | hex. Keep it at least 15 % lighter or darker than the hair so the face reads |
| `hair` | hex |
| `hairStyle` | `short`, `slick`, `balding`, `bun`, `kid`, `long`, `braid`, `longOpen`, `bob`, `curly`, `buzz`, `spiky` |
| `brow` | hex (default: the hair, darkened) |
| `iris` | hex (default brown) |
| `lashes` | true: two lash strokes per eye (reads as feminine) |
| `beard` + `beardK` | stubble/beard colour mixed onto the jaw (`beardK` 0.3 stubble .. 0.7 full beard) |
| `moust` + `moustC` | `full`, `handlebar`, `thin`; colour defaults to the hair |
| `glasses` | true: round spectacles |
| `outfit` | `shirt`, `vest`, `coat`, `poncho`, `dress`, `tunic`, `labcoat` |
| `top` | the main garment colour (torso) |
| `sleeve` | arm colour (default `top`) |
| `shirt` | shirt under a vest / coat / labcoat |
| `tie` | vest / labcoat: a tie colour |
| `susp` | shirt: suspenders colour |
| `belt`, `buckle` | belt colour; `buckle: false` for a sash (tunic) |
| `collar` | dress: the collar colour |
| `skirt` | a skirt over the legs (dress, robes) |
| `apron` | an apron over any outfit (chest to knees) |
| `cape` | a cape colour behind the body (kings, wizards, cloaks) |
| `trim`, `hem`, `emblem` | tunic: neck trim colour, hem band colour, an svg emblem on the chest |
| `pen`, `pen2` | labcoat: the two pens in the breast pocket |
| `poncho` | poncho colour |
| `chain` | vest: a watch chain |
| `pants`, `boots` | legs |
| `hand` | hand colour (gloves) |
| `hat` | `{ kind, ...colours }` - see below |
| `brimShadow: false` | no shadow band on the forehead (automatic for brimless hats) |
| `marks` | svg drawn on the face (a scar, freckles) in head units |
| `custom` | svg that replaces the outfit overlay; `overTorso` adds svg over it. Use it for modern clothes (a T-shirt, a tank top, a suit jacket, body armour): the built-in outfits are period shirts with a belt buckle |
| `girth` | body width, 1 = normal, 1.2-1.35 = a heavy character (torso, arms set wider, thicker legs). Standing front views only: back views, seated and running figures keep the normal body |
| `glasses` | svg in head units over the eyes. Frames go AROUND the eye whites (the whites span x ±0.5 ± 0.6, y -0.66..0.46): lenses drawn inside the whites look wrong |
| `noEars` | true: no ears (helmets that cover them) |

Unknown hair styles, outfits, moustaches or hat kinds print a warning and fall back.

### Hats (`hat: { kind, ... }`)

| kind | colours | for |
|---|---|---|
| (none) | `crown`, `brim`, `band` | the rig's own wide-brim hat |
| `gambler`, `top`, `bowler`, `cap`, `kepi` | `crown`, `brim`, `band` | 19th-century men, soldiers |
| `crown` | `gold`, `velvet`, `jewel`, `jewel2`, `jewel3` | kings and queens |
| `helmet` | `metal`, `plume`, `brim: false` | soldiers, knights, firemen |
| `tricorn` | `crown`, `brim`, `trim`, `emblem: 'skull'` | pirates, 18th century |
| `bandana` | `cloth`, `dots` | pirates, workers, cooks |
| `headband` | `band`, `mark` | craftsmen, athletes, martial arts |
| `beret` | `crown` | painters, sailors, scientists off duty |
| `turban` | `cloth`, `jewel`, `plume` | South Asia, Middle East, North Africa |
| `conical` | `straw` | East and Southeast Asia, farmers |

Brimless hats (`headband`, `bandana`, `beret`) leave the top of the skull to the hair style: with `short`,
`slick` or `balding` the crown above a headband is skin and the character reads bald. Use `spiky`, `buzz`,
`curly` or `bun` under them.

Hats are drawn in head units: the forehead line is at y -0.95, the skull top at -1.5, the skull is ±1.35 wide.
To add a kind, write it in a project `looks.js` as a full `hatSvg` string (or extend `HATS` in `lib/rover.js` and
note it for the maintainers).

## From a description to a look

1. **Silhouette first.** The hat, hair style and outfit are what a viewer reads at 35 % of frame height. Give each
   main character a different silhouette: crown vs helmet vs bare head; bun vs buzz; cape vs apron.
2. **One signature colour per main character**, repeated in nothing else on screen in their scenes. Supporting
   characters and extras take muted, neighbouring tones.
3. **Value contrast inside the figure.** Top and pants differ by at least 20 % in lightness; the skin reads against
   the hair and the top. Very dark tops on dark sets disappear at night; lift them toward a coloured mid-tone.
4. **Age**: grey or white hair, `balding`, `beard` with high `beardK`; for children use `kid` hair and `h` 1.0-1.3.
5. **Period and place** come from hat kind, outfit and colours, not from detail: a samurai is `tunic` + dark
   `top` + `headband` or `helmet`; a scientist is `labcoat` + `glasses`; a pirate captain `coat` + `tricorn` +
   `beard`; a medieval peasant `tunic` + `buckle: false` + earth tones; a Japanese potter `tunic` + `apron`.
6. **Skin tones**: use real, warm human skin tones across the full range (`#f1cfb4`, `#e6b99a`, `#c99272`,
   `#a8724e`, `#8a5a3c`, `#5e3a28`). Never grey or green skin for humans.
7. **Avoid pure white and pure black** in clothes. Near-white (`#e2dcce`) shirts still take the light; pure white
   is reserved for eye whites and teeth, which the compositor protects.

Check every new look on the sheet (`lpv.mjs sheet NAME` -> `qa/sheet_NAME.png`) and in a still in its set before acting with it.

## Held items (`o.holds: { L, R }`)

**Empty hands are the default.** A character holds something only when the narration of that beat is about the
object, or the object explains what the character is doing (the letter being read, the key being handed over, the
phone that rings). Most shots have nobody holding anything: hands gesture, rest, cross.

**Every film draws its own items, from its script.** When you break the narration into beats, list the objects the
story names (a bible, a spray can, a phone, a medal, a test tube) and draw each one in `looks.js` `ITEMS`, in the
film's era and palette. Give two different things two different drawings (a bag of money is not a travel bag). The
stock items below are placeholders from the kit's first film; reusing them makes every film show the same brown
book and the same sack. `lpv.mjs style` warns on each stock item a shot uses: draw your own under the same or a
better name.

Stock placeholders - from the rig: `book`, `coins`, `coin`, `sack`, `wallet`, `bottle`, `lantern`, `chicken`,
`ladle`, `ledger`, `bullets`, `rod`, `shovel`. From the kit: `paper` (a document held by its lower edge), `keys`,
`pitchfork`, `torch`, `cup`, `sword`, `flask`, `flaskGlow` (a glowing potion or chemical), `scroll`, `map`, `bowl`,
`walletB`, `walletS`. A project item with the same name replaces the stock one.

A project item, in `looks.js`:

```js
export const ITEMS = {
  // a tea bowl resting on the open palm; puppet units (u = h/5.6), origin at the palm, y negative is up:
  // the foot sits at y ~0, the rim at -0.3 (compare the kit's 'bowl' in lib/rover.js KIT_ITEMS)
  teaBowl: { mode: 'palm', svg: '<path d="M -0.36,-0.3 Q -0.32,0.02 0,0.03 Q 0.32,0.02 0.36,-0.3 Z" fill="#6a4a3a"/>' +
                                  '<ellipse cx="0" cy="-0.3" rx="0.36" ry="0.07" fill="#a8b8a0"/>' },
};
```

- `mode: 'palm'`: the item rests on the open hand (bowls, cups, coins, books). `'grip'`: the item passes through the
  fist (swords, torches, scrolls, keys, test tubes); draw it centred on the fist with the part above the hand at
  negative y.
- Items stay upright whatever the arm angle. Size: a hand is about 0.5 u across; a held bowl 0.6-1.0 u wide.
  A story object (the thing the scene is about) is drawn a little larger than life (`<g transform="scale(1.3)">`)
  and in a colour that stands out against the holder's clothes and the set: a dark bowl against a dark tunic in a
  night interior disappears.
- An item in the far hand hides behind the head in close poses (see shots-and-acting.md, near arm and far arm).
- Use `path` with explicit coordinates for small shapes; keep the palette flat (2-3 tones, one darker shade side).
- A torso prop (`o.prop: 'name'`, `PROPS` in looks.js) is svg drawn over the torso in puppet units with the origin
  at the feet (the torso spans y -3.25 .. -1.1, x ±1.05): a sash, a medal, a bandolier, a rope.

## Continuity

A character keeps the same look, the same held items and the same side of the frame across the cuts of one scene.
Put the look in `looks.js` once and refer to it by name; do not make a variant for one shot unless the story
changes it (a torn coat, a crown lost) - then make a second named look (`king-fallen`).
