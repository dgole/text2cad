# Mini Rack

## Description

A stackable 3D-printed "mini rack" for two NVIDIA DGX Sparks and one Mac
mini. One script, `rack.py`, produces every part:

- **Trays** — one per device. A vented floor with two side walls, open at the
  front (slide the device in) and the rear (cables, exhaust). The floor is
  a thick plate whose vent slots run wall to wall, so every strip between
  slots is a beam spanning the walls; three front-to-back cross beams at
  full thickness turn it into a grid. Devices stand on it on their own feet.
  Full-height gussets at the rear corners tie each wall to the floor and
  double as the rear stop; the middle of the rear edge stays clear for plugs.
  A low lip across the front keeps the device in: lift its front over the
  lip to slide it in or out, using the finger notch in the middle of the lip.
  Tray depth is derived from the deepest device plus the gusset and lip.
- **Nesting lip** — the outer part of each wall top rises into a lip, and the
  base of every tray has a matching notch, so trays self-align when stacked
  with flush outer faces. Any tray stacks on any other because all share one
  outer width (sized to the widest device). The default cross-section is
  the *wedge*: the lip top and the notch roof slope at `notch_roof_angle`
  (45°), so nothing in the joint overhangs and it prints in PETG without
  supports. Coupons at 45° and 55° both printed cleanly in PETG; 45° won
  because it keeps more vertical face engaged. The original rectangular
  *rabbet* stays selectable, but its flat notch ceiling needs supports in
  PETG and printed badly. All joint geometry comes from one `Joint` class
  in `rack.py`, shared by trays, cap and coupons.
- **Wall-to-floor joint** — the base notch that receives the lip below eats
  into the wall right at the floor. Two things keep the joint solid: the
  floor plate is at least as thick as that notch is tall, so the walls grow
  out of solid floor, and a skirt runs along the inside base of each wall
  (under the device, outside its footprint) to widen the connection and
  bridge the key pockets.
- **Stack keys** — the lips alone only stop sideways slip. Near the rear,
  each wall top carries a key (the lip thickened across the wall) that drops
  into a closed pocket in the base of the tray above (and the cap), locking
  the stack front-to-back. Trays lift straight off; nothing is glued.
- **Guide rails** — added automatically when a device is narrower than the
  bay (the Mac mini), so it sits centred. A rail that would nearly touch
  the wall is merged into it (the Spark, now that the switch sets the width).
- **Rear stop nubs** — blocks behind a device shallower than the tray (the
  switch, the Mac mini), at its rear corners, so a cable tug can't push it
  back. Tall enough to catch the body above the device's feet.
- **Switch tray** — a short bay sized to the TP-Link TL-SG108S-M2, the
  widest device in the rack. Ports face the rear like everything else; the
  DC jack then faces the front and its lead drops through the finger notch
  into the power tray below.
- **Power tray** — a plain utility bay at the bottom for a power strip and
  the wall-wart bricks, so one mains cord leaves the rack. Its height is a
  placeholder until the strip is chosen.
- **Pi tray** — two bare Raspberry Pi 5 boards side by side on standoffs,
  long edges front to back: SD slots at the front, Ethernet and
  USB at the rear, power/HDMI edges facing each other across a centre
  channel (use right-angle plugs there). Both Pis carry an M.2 HAT+ with an
  NVMe, so the standoffs are drilled through: an M2.5 x 16 mm screw from
  under the tray passes through the board into the HAT's spacer, making the
  whole stack captive. A pegs mode exists for bare boards without a HAT.
  No guide rails, rear stop nubs or front lip on this tray.
- **Cap** — a flat vented plate that nests into the lips of the top tray.

Airflow: the DGX Spark breathes front-to-back, which the open front/rear
serve directly. The Mac mini draws air in through its base, which the floor
vents serve. The Pi active cooler draws from above, so that tray gets more
headroom (set per device in `config.json`).

Print orientation: everything prints as exported, floor-down, no supports.
Tray footprint is about 175 x 159 mm, so it fits a 180 mm bed or larger.

## Reference

Device sizes are from spec sheets, not measured — see `devices` in
`config.json`. Verify with calipers before committing to the final prints;
`side_clearance` and `headroom` are the slack around them.

## Build stages

| Stage | What it produces | What to check |
|-------|-----------------|---------------|
| `tray_dgx_spark` | One Spark bay | Spark lifts over the front lip and sits on the floor grid with a little side play; rear gussets catch its back corners |
| `tray_mac_mini` | One Mac mini bay with guide rails | Mac mini sits between the rails against the rear nubs; power button at the rear underside is reachable |
| `tray_pi_pair` | One bay for two Pi 5 boards with M.2 HAT+ | M2.5 screws from below reach the HAT spacers; SD cards reachable at the front; right-angle power plugs clear the centre channel; HAT stack clears the tray above |
| `tray_switch` | Short bay for the 8-port 2.5G switch | Switch lifts over the lip and lands between the rails and the rear nubs; RJ45 plugs clear the nubs |
| `tray_power` | Utility bay for the power strip and bricks | Strip and bricks fit under the tray above; set the height once the strip is chosen |
| `cap` | Top plate | Nests into the lips and keys of the top tray without rocking or sliding |
| `coupon_lower` | Stub of a wall top: lip and key on a short base | Prints cleanly in your material; pair with `coupon_upper` |
| `coupon_upper` | Stub of a wall base: notch, pocket and a strip of floor | Notch surface is clean with no supports; seats on `coupon_lower` without rocking, can't slide fore-aft |
| `stack` | Assembled preview of every bay plus cap | Viewer only — not a print file |

Each stage exports to `output/mini_rack_<stage>.stl`.

Cheap first test: print `coupon_lower` and `coupon_upper` in the material
you'll use, stack them, and judge the notch surface and the fit. Build them
with `--stack-profile`, `--notch-roof-angle`, `--lip-width` and the
clearance flags to compare joint variants before touching config.

## Parameters

All parameters live in [`config.json`](config.json) — the single source of
truth shared by all scripts in this project. `config.json` is self-documenting
via its key names and `_key` comments. Do not duplicate parameter values or
detailed key descriptions here.
CLI flags override config values for one-off tweaks.
