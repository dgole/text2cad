# E-ink stand

## Description

A minimalist desk stand for a Pimoroni Inky Impression 7.3" e-ink screen
(Spectra 6, SKU PIM773) with a Raspberry Pi Zero 2 WH plugged straight onto
the socket on its back. It holds the screen leaning back at an angle and is
powered by one micro-USB cable into the Pi. The finished object is a
Christmas 2026 gift (a quote-a-day display); the software side lives outside
this repo in `~/Documents/e-ink-displays/`.

Material: PLA. The stand carries a few hundred grams at room temperature.

Decisions Dan has made:

- Sits on a desk, screen leaning back. "Minimalist" means sleek, not
  extreme.
- Shape: a wedge with the screen on the sloped front face and everything
  inside. The back slopes too (25 degrees), which opens up the angle at the
  top and gives the insides room.
- The front covers the glass margins so only the image shows. Dan wants
  this to protect the screen as much as for looks.
- The whole back comes off for access to the inside. It is held by screws.
- The board's four buttons are service access only, reached with the back
  off, perhaps once a year. This is not a device with an interface. Rocker
  levers to press them from outside were rejected as too much mechanism.
- Base weights: CKAuto 1/4 oz (7 g) steel adhesive stick-on wheel weights
  from a 60 oz box. They stick straight to the inside floor; nothing is
  modelled for them.

Things about Dan's hardware:

- His board has its buttons on the back face, right along the left edge as
  seen from the front (the later of the two Spectra 6 layouts). They are
  pressed forward, from behind the board toward the front.
- He has no calipers. Treat his measurements as ruler estimates.
- His screws are M2.5, the Raspberry Pi size, left over from Pi projects
  (confirmed: one would not start in an M2-sized post). Lengths not
  confirmed. The design takes M2.5 x 6 or M2.5 x 8 everywhere: four for the
  clamps, two for the back panel. Nothing longer than 8 mm in a clamp post,
  or it bottoms out just behind the visible front face.
- The Pi stays plugged onto the screen's header with no standoffs. Dan does
  not want to pull it off again; nothing in the stand needs it removed.
- The printed seat coupon and its first four clamps have M2-sized holes.
  The board dropped into that coupon perfectly.

How it goes together:

- `shell` prints face-down, so the front and sides are seamless and the
  face takes the bed finish. The only seams are where the back panel meets
  it: a line near the back edge of each side, and one below the top rail.
- The board drops in from behind onto four corner pads, located by low
  fences outside its corners. Four `board_clamp`s screw to posts beside the
  board and hold its left and right edges down. Nothing touches the glass.
  The clamps can be turned on their screws if a toe lands on a component.
- `back_panel` has a bevelled top edge that tucks under the shell's top
  rail. To fit it, slide it up under the rail and screw the bottom edge to
  the two floor posts; to remove it, undo the screws and slide it down.
- The power cable leaves through the notch in the panel's bottom edge.

Confirmed on the printed seat coupon with Dan's real board (2026-12-22):

- The board drops between the fences perfectly.
- From the front the window frames the image; Dan called it flawless.
- The clamps sit correctly on post and board edge, so the guessed glass
  thickness is close enough.
- The back of the board is clear inward of all four clamp toes, with room
  to spare. Dan asked for more reach, so `clamp_overlap` went from 1.5 to
  2.5. He noted the clear spots are specific to the current clamp
  positions; moving `clamp_heights` would need a fresh look at the board.

Still not verified:

- How an M2.5 screw bites in the posts. The coupon and first clamps were
  printed with M2-sized holes.
- The back panel's fit on the shell: no test print, at Dan's choice, for
  time.
- The 15 mm depth with the power plug in.

Only the 7.3" is being designed. Dan also owns the 4.0" (PIM789); its drawing
is in `reference/` in case a second stand follows.

## Reference

- `reference/pimoroni_inky_impression_7.3_drawing.jpg` and
  `..._4.0_drawing.jpg` — Pimoroni's dimensional drawings, from the product
  page <https://shop.pimoroni.com/products/inky-impression>. They are drawn
  from the display side with the rear parts showing through, so rear
  silkscreen text reads mirrored. Every board dimension in config comes from
  the 7.3" drawing and is not yet calipered.
- The drawing does not give depths. Unknown until measured: glass thickness,
  board thickness, and how far the Pi and its plug stand off the back.
- The glass is fragile. Hold the board by its edges or its four M2 corner
  holes; never clamp the glass.
- The flat ribbon cable from the glass reaches the back of the board near
  the bottom centre. The drawing suggests it passes through a slot in the
  board just below the glass, not around the bottom edge; not confirmed on
  the real board. Either way, keep the bottom centre free on both faces.
- The Pi's micro-USB power socket points down, so the cable leaves downward
  from behind the right half of the screen (seen from the front).

Existing printable designs worth studying (none are in this repo; the model
sites block automated downloads, so Dan fetches any STL by hand):

- Slim frame, clevercode — plain frame plus friction-fit back:
  <https://www.printables.com/model/1522781-slim-frame-for-pimoroni-inky-impression-73-2025-sp>
- Frame with buttons, maxman — remix with a deeper back for the Pi Zero,
  cable notch, lean-back feet:
  <https://makerworld.com/en/models/3648780-inky-impression-7-3-frame-with-buttons>
- v2026 case, Josh — the one found that targets rear-button boards:
  <https://makerworld.com/en/models/2835207-pimoroni-inky-impression-7-3-v2026-case>
- Pimoroni's own front bezels (4", 7.3", 13.3"), fixed with M2 screws:
  <https://www.printables.com/model/1727444-inky-impression-bezels>
- FrameOS parametric case (OpenSCAD, no licence stated — read, don't copy):
  <https://github.com/FrameOS/cases>

## Build stages

| Stage | What it produces | What to check |
|-------|-----------------|---------------|
| `fit_plate` | Superseded by `seat_coupon` for fit testing; kept until Dan says to drop it. Thin plate the size of the board, with the image window, four corner holes and four notches in the left edge | Lay it on the front of the screen, notches to the left. Outline matches the board; window frames exactly the live image; an M2 screw drops through each hole into the board's corner hole; notches are level with the buttons behind. |
| `seat_coupon` | Only the part of the shell the board touches: bezel around the window, corner pads, fences and clamp posts. About 26 g | The test print to do first, with four `board_clamp`s. Board drops between the fences without force or slop; from the front the window frames the image evenly; a strip of paper slides between glass and bezel; each clamp sits flat on its post and on the board's edge; M2.5 screws bite in the posts; no pad or clamp toe lands on a component. |
| `shell` | Front face, sides and floor in one piece, as printed (face down) | The main print. Board drops onto the corner pads between the fences; window frames the image with a hair of margin; a screwdriver held square to the face reaches all four clamp posts. |
| `back_panel` | Removable back, as printed (outside face down) | Top edge tucks under the rail, both screws find their posts, tabs sit just inside the side walls, cable fits the notch. |
| `board_clamp` | One clamp; print four | Toe sits flat on the back of the board's edge with the bar flat on its post. |
| `assembly` | Shell, back panel and clamps together, standing as on a desk | Look-at model only, not a print. |

Each stage exports to `output/eink_stand_<stage>.stl`.

## Parameters

All parameters live in [`config.json`](config.json) — the single source of
truth shared by all scripts in this project. `config.json` is self-documenting
via its key names and `_key` comments. Do not duplicate parameter values or
detailed key descriptions here.
CLI flags override config values for one-off tweaks.
