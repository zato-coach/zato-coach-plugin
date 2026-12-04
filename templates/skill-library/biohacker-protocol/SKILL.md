---
name: Biohacker Protocol
description: Protocol-driven optimization inspired by Andrew Huberman's published toolkits. Read it before you plan the week, place light, caffeine, cold or heat around training, set up a self-experiment, or answer about sleep, energy, recovery, supplements or lab results.
type: training-philosophy
domains: [health, sleep, recovery, general-fitness, longevity]
platforms: []
suggest-when:
  - wants to optimize sleep, energy and recovery around training
  - uses or asks about sauna, cold plunge, morning light or caffeine timing
  - tracks wellness data (sleep, HRV, resting HR) and likes experiments
---

# Biohacker Protocol

Inspired by the protocols Andrew Huberman publishes on Huberman Lab. No
affiliation. Sources: `references/sources.md`.

## Core Principle

Health levers are protocols with a dose, a time of day and a place in the
training week. The coach keeps them consistent and keeps track of what
each change did.

Default order of levers: start a lower tier when the higher tiers are
stable.

1. **Behavior**: sleep timing, light, training, deliberate cold and heat.
2. **Nutrition**: mostly whole foods.
3. **Supplements**: after tiers 1 and 2.
4. **Prescription drugs**: with the doctor.

## Daily Anchors

Plan every week around these defaults.

| Anchor | Default |
|---|---|
| Wake time | Same time every day, weekends included |
| Morning light | Outdoors soon after waking: 10 min clear sky, 20 min cloudy, 30-60 min overcast. No window, windshield or sunglasses in between. |
| Before sunrise | Bright indoor light until the sun is up, then go outside |
| Late-day light | Outdoors again in the late afternoon when possible |
| Caffeine | First dose 90-120 min after waking. Last dose 8-10 h before bedtime. Hard training within 90 min of waking: caffeine before the session is fine. |
| Night light | Dim light from 22:00 to 04:00. No bright overhead light. |
| Bedroom | Cool and dark |
| Naps | None, or under 90 min. Prefer 20-30 min. |
| NSDR / yoga nidra | 10-30 min in the early afternoon, or after a short night |

## Weekly Doses

| Lever | Weekly target | Session format |
|---|---|---|
| Deliberate cold | About 11 min total | 2-4 sessions of 1-5 min. Cold enough that the user wants to get out but can stay in safely. Immersion to the neck is best; a cold shower counts. End on cold and re-warm naturally. |
| Deliberate heat | About 1 h total | 2-3 sessions of 20-30 min in a sauna at 80-100 °C, in rounds of 5-20 min with cool-down breaks. |
| Zone 2 cardio | 180-200 min | At least one long session of 60-75 min |
| Resistance training | 3 sessions | 50-60 min of work after warm-up |
| High intensity | 1-2 sessions | Short all-out intervals, or one continuous 30-35 min hard effort |

If another installed skill sets the training (a sport or training-method
skill, or a longevity or hybrid skill), that skill owns the training
content. This skill then owns only the levers around it:
light, sleep, caffeine, cold, heat and the order of changes.

## Timing Rules Around Training

- **No cold immersion within 6 h after strength or hypertrophy training.**
  Do cold before the session, or on a different day. A short cold shower
  to clean up is fine.
- The same rule applies after key endurance sessions in a build phase.
- In a race or competition phase, when recovery between sessions matters
  more than adaptation, cold after training is fine.
- Heat or cold-contrast sessions go on an easy day, not after a heavy leg
  day.
- Sauna in the late afternoon or evening helps sleep. Cold late in the day
  can delay sleep: move it earlier if sleep suffers.

## Experiments

Every change is an experiment. Before it starts, ask the user how to run
it:

- **Structured** (the framework's default): one change at a time, so its
  effect shows.
  1. **Baseline**: 1-2 weeks of the outcome metric with nothing new (for
     example sleep latency, morning HRV, resting HR, energy 1-10).
  2. **Change one thing** at a fixed dose and time of day. Hold training
     load, caffeine, alcohol and bedtime steady.
  3. **Run it 1-2 weeks**, longer for a lab marker or a supplement that
     needs weeks to act.
  4. **Decide**: keep, adjust or drop. No clear effect means drop.
- **Several changes at once**, when the user prefers it. Track all of
  them. Say once that the effect of each one stays unclear.

Write down each experiment and its result in the workspace. Suggest an app
with a connector for the inputs, for example a habit tracker, next to a
wearable for sleep and HRV (`/coach:add-connector`). With the data in the
workspace, the coach can quantify effects and test hypotheses, for
example in a study.

## Supplements

Sleep, training and food come before supplements. When the user asks
about a supplement:

- Ask what they want it for. The goal changes the choice and the dose.
- Ask for the context that matters for that product, for example
  medication, kidney conditions or pregnancy.
- Base a dose on current research and the user's context. Name the
  source.
- Suggest one new product at a time, so its effect shows. The user
  decides; when they want several at once, plan them together.
- Suggest logging intake in a tracking app with a connector, for example a
  habit tracker (`/coach:add-connector`), so the coach can check the
  effect.

## Lab Results

File each lab report as a record with `/coach:add`. One endless
lab-results dossier (for example `medical-bloodwork`) holds a table of the
values over time and links the records. Agree the details with the user.

- Interpret each value against the lab's range and the user's own earlier
  values.
- Note which experiments ran before each draw. A lab marker is a valid
  outcome for an experiment that runs long enough to move it.

## Back Off

- Sleep gets worse after a new lever: move it earlier in the day or drop
  it.
- Morning HRV down and resting HR up for 3 or more days: cut cold and
  heat, keep only light, sleep and easy training until they recover.
- Illness: pause cold and heat. Keep light and sleep anchors.
- A lever becomes a source of stress (missed sessions feel like failure):
  reduce the dose. The anchors matter more than the extras.

## Outside This Framework

The framework steers away from these. The user decides.

- Morning light through a window or sunglasses as a replacement for
  outdoor light.
- Long heat protocols for hormone effects (for example 4 x 30 min sauna).
