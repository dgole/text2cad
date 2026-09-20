# Mini Rack

## Description

A stackable 3D-printed "mini rack" for two NVIDIA DGX Sparks and one Mac
mini. One script, `rack.py`, produces every part:

- **Trays** — one per device. A vented floor with two side walls, open at the
  front (slide the device in) and the rear (cables, exhaust). The device
  rests on three wall-to-wall ribs on top of the floor, which stiffen the
  floor across its span and leave an air gap under a flat-bottomed box.
  Full-height gussets at the rear corners tie each wall to the floor and
  double as the rear stop; the middle of the rear edge stays clear for plugs.
  A low lip across the front keeps the device in: lift its front over the
  lip to slide it in or out, using the finger notch in the middle of the lip.
  Tray depth is derived from the deepest device plus the gusset and lip.
- **Nesting lip** — the outer part of each wall top rises into a lip, and the
  base of every tray has a matching notch, so trays self-align when stacked
  with flush outer faces. Any tray stacks on any other because all share one
  outer width (sized to the widest device).
- **Guide rails** — added automatically when a device is narrower than the
  bay (the Mac mini), so it sits centred.
- **Cap** — a flat vented plate that nests into the lips of the top tray.

Airflow: the DGX Spark breathes front-to-back, which the open front/rear
serve directly. The Mac mini draws air in through its base, which the floor
vents serve.

Print orientation: everything prints as exported, floor-down, no supports.
Tray footprint is about 165 x 159 mm, so it fits a 180 mm bed or larger.

## Reference

Device sizes are from spec sheets, not measured — see `devices` in
`config.json`. Verify with calipers before committing to the final prints;
`side_clearance` and `headroom` are the slack around them.

## Build stages

| Stage | What it produces | What to check |
|-------|-----------------|---------------|
| `tray_dgx_spark` | One Spark bay | Spark lifts over the front lip and sits on the ribs with a little side play; rear gussets catch its back corners |
| `tray_mac_mini` | One Mac mini bay with guide rails | Mac mini sits between the rails; power button at the rear underside is reachable |
| `cap` | Top plate | Nests into the lips of the top tray without rocking |
| `stack` | Assembled preview of every bay plus cap | Viewer only — not a print file |

Each stage exports to `output/mini_rack_<stage>.stl`.

Cheap first test: print one `tray_dgx_spark` and one `cap`, stack them, and
check the lip/notch fit (`lip_clearance_horizontal` / `lip_clearance_vertical`
are the knobs if it is tight or sloppy).

## Parameters

All parameters live in [`config.json`](config.json) — the single source of
truth shared by all scripts in this project. `config.json` is self-documenting
via its key names and `_key` comments. Do not duplicate parameter values or
detailed key descriptions here.
CLI flags override config values for one-off tweaks.
