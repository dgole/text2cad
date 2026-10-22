---
name: new-project
description: Starting a new part design from the project template — what to ask the human up front, how to set up config.json with marked placeholders, what the first cheap test stage should be, and registering the project in the build baseline. Use when the human describes a new thing to design rather than a change to an existing project.
---

# New project

A new project is a conversation that ends in a directory under `projects/`.
The template gives you the skeleton; the human gives you the object; the
first print tells you both whether you understood each other.

## Before building anything

Ask, or state your assumptions about:

- **What goes in or on it, and its dimensions.** Spec sheets are a start;
  calipers are the truth. Ask about the underside (feet, raised bases,
  vents) and the back (ports, plugs, cable bend room), not just the outline.
- **How it's used.** Slid in from the front? Lifted out? Stacked? Serviced
  often or set and forgotten? This decides lips, stops and access.
- **The printer** is known (see Environment in the repo guide); don't ask
  for it. Decide PLA or PETG for this part and say why: PLA creeps under
  warm sustained load where PETG doesn't.
- **Photos**, into `reference/`. You can read shape and relationships from
  them, never dimensions.

Don't block on answers you can work around. Put a placeholder in config,
mark it as one, and say what it is.

## Setting up

```bash
cp -r _template/ projects/<project_name>/
```

Then:

1. **`config.json` first.** Every dimension you know or assume, with a
   `_key` comment where the name isn't enough and `PLACEHOLDER` in the
   comment for anything unmeasured. Derived values go in code, not here.
2. **One script, one simplest stage.** Usually a flat profile plate or the
   one interface that everything else depends on. Register it in `STAGES`,
   expose the dimensions worth overriding in `PARAMS`, and follow the script
   conventions in the repo guide.
3. **Build it and look at it.** Run the script, check it's one valid solid,
   render it, read the picture.
4. **`AGENTS.md` for the project.** What it is, what it holds, the stages
   table with what each test print checks. Don't restate config values.
5. **Register the baseline** for this project only:
   ```bash
   python build.py <project_name> --snapshot
   python build.py <project_name> --check
   ```

## The first print

Recommend the cheapest print that tests the riskiest assumption — the
outline against the real object, or one nesting joint — and say what to
look for. Full parts come after the interface fits. From here the
design-iteration skill takes over.
