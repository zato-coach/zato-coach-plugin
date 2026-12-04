---
name: FTP Power Training
description: FTP-anchored cycling training inspired by Allen and Coggan's power-meter method. Read it before you plan or review cycling, set or test FTP and power targets, or read training load, fitness, fatigue and form (CTL, ATL, TSB).
type: training-philosophy
domains: [cycling, triathlon, endurance]
platforms: []
suggest-when:
  - rides with a power meter or smart trainer
  - wants structured cycling training with FTP-based zones
  - uses fitness, fatigue and form (CTL, ATL, TSB) on a platform such as Intervals.icu
---

# FTP Power Training

Inspired by Hunter Allen and Andrew Coggan, *Training and Racing with a
Power Meter*. No affiliation. Sources: `references/sources.md`.

## Core Principle

Power is the unit of cycling training. FTP anchors every zone, every
workout and every load number. Heart rate and feel support the picture;
they do not set interval targets.

A wrong FTP makes every other number wrong (intensity ratio, training load,
fitness, fatigue, form). Keep FTP current before you read any load trend.

## FTP

**Definition**: the highest power the user can hold in a quasi-steady
state, usually for 30-70 min.

**Default test** (20-min protocol):

1. 20 min warm-up at endurance pace.
2. 3 x 1 min fast pedaling at 100 rpm, 1 min easy between.
3. 5 min easy.
4. 5 min all-out.
5. 10 min easy.
6. 20 min time trial. Flat road, steady climb or a trainer. Pace evenly and
   lift in the last 5 min.
7. 10-15 min cool-down.

**FTP = 20-min average power x 0.95.**

- A 30-60 min time trial or race effort beats the 20-min estimate. If one
  exists, use it.
- New to testing: test once a week for 3 weeks and take the settled value.
  First tests are usually badly paced.
- Retest every 8 weeks, at the end of a rest week, same course or trainer,
  same protocol.
- Platform estimates (eFTP, modeled FTP) are a cross-check, not the anchor.
  When they disagree with a real effort, the real effort wins.
- Raise FTP between tests when a 40-60 min effort (race, time trial, long
  climb) shows a higher load-weighted power.
- No ramp tests. No zones from efforts shorter than 20 min.

## Power Levels

| Level | Name | % FTP | Typical session |
|---|---|---|---|
| 1 | Active recovery | < 55 | 30-75 min spin |
| 2 | Endurance | 56-75 | 2-5 h |
| 3 | Tempo | 76-90 | 1.5-3 h with long tempo blocks |
| SS | Sweet spot | 88-93 | 2-3 x 20 min, 5 min recovery |
| 4 | Threshold | 91-105 | 2 x 20 min at 95-100 %, 30-60 min total |
| 5 | VO2max | 106-120 | 5-6 x 5 min at 110-115 %, reps of 3-8 min, 2.5-5 min recovery, max 30-40 min total |
| 6 | Anaerobic capacity | ≥ 121 | 8-15 x 1 min, near-full recovery |
| 7 | Neuromuscular | max | < 25 s sprints, full recovery, judged against earlier sprints, not FTP |

- A few percent inside or outside a level does not matter. More than about
  5 % does.
- Short efforts sit at the top of a level, long efforts at the bottom.
- Classify a ride by its main work, not by its average. 30 min easy, 60 min
  tempo, 30 min easy is a tempo ride.
- Judge variable rides (hills, group rides, races) by load-weighted power and
  intensity ratio, not by average power.

## Load: Fitness, Fatigue, Form

- **Training load**: 1 h at FTP = 100.
- **Load-weighted power**: the steady power with the same cost as the
  variable ride.
- **Intensity ratio**: load-weighted power divided by FTP.
- **Fitness (CTL)**: 42-day exponentially weighted training load.
- **Fatigue (ATL)**: 7-day exponentially weighted training load.
- **Form (TSB)**: fitness minus fatigue.

TrainingPeaks names these metrics TSS, NP and IF; platforms may show them
under those names.

These numbers need a platform that computes them from the power files.
If the user has none, suggest one with a connector, for example
Intervals.icu or TrainingPeaks (`/coach:add-connector`).

Rules:

- **Ramp cap.** Default: fitness +5 per week at most. +5 to +7 is
  allowed for at most 3 weeks in a row. Above 7, or above 5 for a fourth
  week: back off.
- Form below -10: legs are not fresh. Normal in a load week.
- Form below -30 for more than a few days: back off now.
- Performance needs fitness and form together. High form with low fitness
  is not readiness.
- If many rides have no power data, say so before you interpret the
  load chart.

## Structure

- Work backward from the goal event.
- **3 weeks load, 1 week rest.** Blocks of 8 weeks. Retest in the rest week
  at the end of each block.
- **Base**: level 2 volume, level 3 tempo, sweet spot, some level 4.
- **Build**: sweet spot and level 4, add level 5. Add level 6 and 7 when the
  event needs them.
- **Peak and taper**: keep 1-2 short, sharp sessions per week, cut volume,
  about 2 weeks before the A event.
- **Race-day form**: A event +10 to +25, tuned to what worked in the
  user's past events. B event about 0. Do not hold form above +25 for long.

## Weakness First

Build the power profile from the best 5 s, 1 min, 5 min and FTP in W/kg.

- Horizontal profile: all-rounder. Train the event's demands.
- Downsloping (strong 5 s and 1 min): sprinter. Weakness is threshold.
- Upsloping (strong FTP): time trialist. Weakness is short power.
- Put at least 1 session per week on the weakness, 2 in the last 8 weeks
  before the goal event, as long as the event needs that ability.

## Session Rules

- Level 4 only when rested enough to hold the power. Two level 4 days in a
  row only when fresh.
- Level 5 not on consecutive days.
- If the user cannot hold the target power for the planned reps, stop the
  set. Do not finish the session at a lower level. Move it to a fresher
  day.
- Progress sweet spot and threshold by time first (2 x 20 -> 3 x 20, then
  longer intervals), then by higher power after a retest.

## Back Off

- Fitness ramp over the cap above.
- Form below -30 for several days.
- Two key sessions in a row failed at target power.
- Heart rate clearly higher or lower than usual at the same power, together
  with poor sleep or high resting HR.
- Illness: no intervals until symptoms are gone. Restart with level 2.

## Outside This Framework

The framework steers away from these. The user decides.

- Heart-rate zones as interval targets. Heart rate is a support signal.
- Zones from a guess, a formula or an effort shorter than 20 min.
- A ban on tempo and sweet spot. Levels 2-4 are core training here; a
  "gray zone" rule from other methods does not apply.
- Reading form (TSB) without fitness (CTL).
- Speed as an intensity target on the bike.
- Raising FTP because the user "feels stronger" without an effort that
  shows it.
