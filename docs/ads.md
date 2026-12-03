# Ads and product films

Motionboard makes short ads the same way it makes music videos: a board, plates, clips and a finish. A few
tools are there for ads in particular.

## The product-ad mode

`mb draft --mode product-ad` builds a board that ends on a close-up hero shot of the product, with empty space
at the top for the brand name. Its finishing pack sets the brand, tagline and web address over that shot and,
in the tail, a small "Made with Motionboard" credit:

```bash
mb theme -p <id> --set "brand=Old Root Cellars" --set "tagline=Some things take their time." \
  --set url=oldroot.example --set credit=on
```

For a real product, finish twice: once with `credit=on` for a showcase, once with `credit=off` to run as the ad.

## Cut on the action

A clip animates one picture forward for a few seconds. It does not complete a change of state, so a grape that
is plucked, flies and lands is four shots, not one: the hand closes on the grape, the stem snaps, the grape in
the air, the splash. Give each idea a length in the shots file and the cuts follow the board, snapped to beats:

```json
{"shots": [
  {"visual": "a hand closing on the last grape", "action": "the fingers tighten on the grape", "seconds": 1.6},
  {"visual": "the stem, close", "action": "the stem snaps", "seconds": 0.9, "sound": "pop@0.3"},
  {"visual": "the grape in the air over the vineyard", "action": "the grape tumbles through the air", "seconds": 1.8},
  {"visual": "a glass of red wine", "action": "the wine leaps up in a crown splash", "seconds": 2.2,
   "sound": "splash@0.2"}
]}
```

`mb draft` flags a shot that asks for a chain of changes, a shot that mixes time-lapse with slow motion, and a
shot with real people and no hand-written motion prompt.

## Sound

`sound` places effects in a shot: splash, pour, clink, whoosh, pop, thud, chime, sizzle, rumble, wind. They are
made on the Mac, with no download or credits, and `mb finish` mixes them under the music. Make the music bed a
few seconds longer than the cut (`mb music --seconds 26` for a 22 s ad) so it plays on under the end card.

## Checking takes

Every new take is compared with its plate (`mb qa`, using Apple Vision on the Mac): people or faces that were not
in the plate, an animal that leaves or loses its shape, and a picture that drifts far from the plate by the end.
A flagged take needs `--accept-flags` and a note before it is approved. The check cannot see whether the action
happened or a small new object appeared, so watch every take. `mb cut` makes a quick preview of the takes in
use with the music, before the clips are approved.

## Your own look

`mb look add --file look.yaml` stores a look (slug, name, world, style_line, no_figure_line, negative,
realistic) in the database, without changing the repo.
