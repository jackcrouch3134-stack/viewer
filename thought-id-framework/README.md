# Thought ID System

A framework for giving every human thought a unique identification number and
mapping where thoughts come from, where they live, and how they connect.

- `docs/mind-map.md` — the map of the inside of the mind (regions + flows)
- `src/thought_id.py` — ID generation, parsing, and trace-back
- `src/example.py` — a small worked example
- `src/live_thought.py` — a thought whose ID updates continuously, with a throttle
- `live.html` — open in a browser: type a thought and watch its ID update (throttle slider)

## ID format

`T-000142-S3-A`

| Part | Meaning |
|------|---------|
| `000142` | permanent sequence number, never reused |
| `S3` | source region code (see mind map) |
| `A` | status: A active, I isolated, M merged, D dropped |

Each thought also stores a `trigger` (the ID of the thought or external event
that caused it), so any thought can be traced back to its origin.

## Use

```bash
python3 src/example.py
```

- `src/process_log.py` — process accountability log: reason, actor, duration, terrain, principle check per revision
- `src/make_sample.py` — builds `docs/sample_session.json`
- `replay.html` — replay a session; optional local video syncs by timestamp to the thought path and terrain
- `src/matrices.py` — experience matrix, emotion matrix (Plutchik's 8), experience-by-emotion matrix, and validity checks (test-retest, prediction error)
- `FRAMEWORK.md` — one-page summary
- `src/positions.py` — position IDs: spherical (SPH), task/body (TSK), interim (INT), plus sphere shift between thoughts
- `src/expressions.py` — physical expression (EXP), urge-before-action (URG), returning "ghost" thoughts (GHO)
- `particles.html` — interactive particle brain: neurons and pulses, environment particles (E-IDs) streaming in, thoughts as gas-like clouds (T-IDs, revising live), generative particle IDs, measurement log export
- `brain.html` — simulated brain view: region glow from the log, matter-of-fact current state, labeled forecast, emotional residue, loop warning
- `ghosts.html` — sight-only view: ghost thoughts drawn on a sphere, returns darken and link back to the origin (IDs hidden by default)
- `src/fixation.py` — fixation guard: slows ID updates on a stuck/looping thought and prompts a release, then recovers
- `src/fixation_example.py` — worked example
- `src/expressions_example.py` — worked example
- `src/positions_example.py` — worked example
- `src/matrices_example.py` — worked example with ratings

## Validity

The digits in an ID are labels, not measurements. This system gains validity from
testing, not from number meanings: (1) test-retest — the same person rating the
same thoughts twice should agree; (2) prediction — an experience's past emotions
should predict the emotions of its next thought; (3) comparison against an
independent measure (e.g. a standard mood questionnaire) once real data exists.
