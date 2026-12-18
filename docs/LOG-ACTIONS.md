# Programmable log actions (draft)

The log is the last level of **researcher → project → subject → log**. Instead of a fixed list of
experiment types, each kind of log entry is defined by a *log action*.

## What a log action is

A named, **versioned** definition with:

| Part | Holds |
|---|---|
| `fields` | what the user fills in (typed: text, number with unit, date, choice, arena, device, file) |
| `steps` | what runs, in order: module calls (Trita, OpenLabVision), waits, checks, manual confirmations |
| `outputs` | the files and values it links back to the subject and project |
| `rules` | checks before it may start (e.g. valid ethics protocol, device calibrated, subject not excluded) |

A **log entry** stores the action's name and version, the values filled in, the operator and time,
and links to the files and results it produced.

## Rules

- A definition is never changed once an entry uses it; editing creates the next version.
- Modules are called through their module interface only, with IDs passed in; they write their own
  files and return paths and values.
- The built-in actions are ordinary definitions shipped with the program: note, procedure
  (surgery, implant, injection), weight/health check, ephys recording, Y-maze, open field, home cage.

## Example: Y-maze with recording and video

```yaml
action: y-maze
version: 1
title: Y-maze spontaneous alternation
fields:
  - {name: arena, type: arena, test: y-maze}
  - {name: duration, type: number, unit: min, default: 8}
  - {name: notes, type: text, required: false}
rules:
  - protocol_valid
  - device_calibrated: trita
steps:
  - {module: trita, run: record, with: {channels: [6, 7, 8], rate_hz: 1000, sync_led: true}}
  - {module: openlabvision, run: capture, with: {camera: "{arena.camera}"}}
  - {wait: "{duration} min"}
  - {stop: all}
  - {module: openlabvision, run: analyse, with: {test: y-maze, sync_from: trita}}
outputs:
  - {recording: trita}
  - {video: openlabvision}
  - {metrics: [arm_entries, alternation_pct, distance_cm]}
```

## Open questions

- Definition format: declarative (YAML/JSON, as above) only, or Python plugins for actions that
  need real logic? A mix: YAML for most, Python for the rest?
- Who may create or change definitions (admin only, or researchers within their project)?
- How the UI form is generated from `fields`, and how a step reports progress and errors.
- How a running action recovers after a crash halfway (which steps are safe to repeat).
