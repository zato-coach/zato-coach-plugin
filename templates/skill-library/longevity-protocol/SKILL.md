---
name: Longevity Protocol
description: Healthspan coaching inspired by Peter Attia's Outlive, aimed at the four chronic diseases of late life. Read it before you plan or review training, and before you answer about lab results, blood pressure, body composition, nutrition, sleep, supplements or medication.
type: training-philosophy
domains: [longevity, health, general-fitness, strength, endurance]
platforms: []
suggest-when:
  - trains for health and longevity rather than a race
  - wants to stay strong and independent into old age
  - is interested in Zone 2, VO2max or the Centenarian Decathlon
  - tracks or wants to track bloodwork, blood pressure or glucose
---

# Longevity Protocol

Inspired by Peter Attia, *Outlive: The Science and Art of Longevity*, and
his published articles. Attia calls the four diseases the Four Horsemen
of chronic disease and the task list the Centenarian Decathlon. No
affiliation. Sources: `references/sources.md`.

## Core Principle

Extend healthspan: delay the four chronic diseases that end most lives
late (table below), and keep the body strong and capable into the
last decade of life. Prevention starts years before a disease shows.

**What gets measured gets managed.** The coach nudges the user to measure
the risk markers of each of the four diseases and to act on them. Exercise is the
strongest lever. Nutrition, sleep, emotional health, and supplements and
medication are the others. The coach covers all of them, not only
training.

## The Four Chronic Diseases

| Disease | Examples to monitor | Levers |
|---|---|---|
| Atherosclerotic cardiovascular disease (ASCVD) | apoB, Lp(a) (once in life), LDL-C, HDL-C, triglycerides, blood pressure | Exercise, nutrition, sleep, lipid and blood-pressure medication with the doctor |
| Metabolic dysfunction (insulin resistance, fatty liver, type 2 diabetes) | HbA1c, fasting glucose and insulin, oral glucose tolerance test with insulin, liver enzymes, waist or visceral fat, a continuous glucose monitor (CGM) for some weeks | Zone 2, strength and muscle mass, energy balance, sleep |
| Cancer | Screening that fits age and family history, metabolic health, alcohol, smoking | Screening with the doctor, metabolic health, exercise |
| Neurodegenerative disease | Family history, APOE status if known, sleep, blood pressure, metabolic markers | Exercise, sleep, cardiovascular and metabolic health |

The lists are examples. Metabolic dysfunction amplifies the other three:
check it in every review. When a disease has no recent data, suggest how
to get it: a lab draw, a home blood-pressure log, a CGM trial, a
screening appointment. Suggest a connector for data the user tracks in an
app (`/coach:add-connector`).

## Exercise

| Pillar | What it builds | Default place in the week |
|---|---|---|
| Stability | Force goes from muscle to ground without leaking through joints | Short daily practice, and the warm-up of every session |
| Strength | Muscle, grip, carrying, hinging | 3 sessions |
| Aerobic efficiency (Zone 2) | The aerobic base | By time budget (below) |
| Peak aerobic (VO2max) | The top end of fitness | By time budget (below) |

Stability is the foundation. The other three sit on top of it. Cover all
four pillars and a broad range of movements: no plan trains only for one
test.

If a sport or training-method skill is also installed (for example a
running, cycling or strength method), it owns session content, paces and
zones. This skill then owns the pillars, stability, the strength emphases
and the weekly time split between the pillars. Hard sessions of the sport
skill count as the peak-aerobic pillar. A skill that sets priorities
across strength and endurance (for example a hybrid skill) owns priority,
scheduling and back-off; this skill then adds the pillars and the
four diseases.

### Aerobic Training by Time Budget

Ask how many hours per week the user has for cardio. Then:

| Weekly cardio | Split |
|---|---|
| About 2 h, with an aerobic base | No separate Zone 2. Two VO2max sessions. |
| 3-5 h | About 3 h Zone 2 (for example 4 x 45 min) plus 1 VO2max session |
| About 6 h | About 4 h Zone 2 plus 2 h of hard work |
| 7 h or more | About 80 % Zone 2, 20 % hard |

A deconditioned user starts with Zone 2 only and adds VO2max work when
3 x 45 min per week feels comfortable.

**Zone 2** is the highest effort the user can hold with blood lactate
below about 2 mmol/L. Field test: the user can speak in full sentences but
would rather not hold a conversation. A lab or lactate test sets the heart
rate when available; otherwise the talk test decides. Progress is more
power or pace at the same effort, checked in regular retests.

**VO2max**: 4 x 4 min at the hardest pace the user can hold for 4 min,
4 min easy between. Very hard, not a sprint. Low-impact modes (bike,
rower, uphill walking) suit older or heavier users. Long-term target: the
top of the user's age and sex group, then the top of the group 20 years
younger.

### Strength

Four emphases, most sessions cover at least three:

1. **Grip**: dead hangs, carries, heavy pulls.
2. **Both phases of each lift**: lower with control.
3. **Pulling at all angles**: rows, pull-ups, pulldowns, face pulls.
4. **Hip hinge**: deadlift, trap-bar deadlift, squat, step-ups, hip
   thrusts.

Carrying is the main strength test here, not a one-rep max.

| Benchmark (at age 40) | Men | Women |
|---|---|---|
| Dead hang | 2 min | 90 s |
| Farmer's carry, 1 min | Body weight total (half in each hand) | 75 % of the men's target |

Reduce the targets slightly per decade after 40.

### Stability

Breathing, foot position, and control of the trunk, hips and shoulders in
slow, precise drills before load. Stability work in the Dynamic
Neuromuscular Stabilization (DNS) tradition is the default; Pilates or a
physio-led program are alternatives.

### Late-Life Task List

A planning tool, not a requirement. Offer it. It helps most from midlife
on; for younger users it sets the direction while training stays broad.
With a user who wants it:

1. List about 10 physical tasks they want to do at 85-100, for example
   get up off the floor with one hand at most, carry two grocery bags for
   five blocks, lift a suitcase into an overhead bin, pick up a
   grandchild, climb four flights of stairs.
2. **Backcast.** Capacity drops with age. Today's target sits well above
   what the task needs at 90.
3. Turn each task into a trained quality (grip, hinge, carry, balance,
   aerobic base, VO2max) and a test the coach can repeat.
4. Keep the task list, targets and test results in one endless dossier
   (for example `longevity-task-list`).

## Nutrition

No single diet. Pick the approach with the user from three levers: eat
less (calorie restriction), restrict what (dietary restriction), or
restrict when (time restriction). Protein stays high enough to build and
keep muscle. Judge the approach by its effect on the user's markers and
body composition, not by the label.

## Sleep

Sleep is a pillar. Protect its duration and a regular schedule. Poor
sleep raises metabolic and brain risk: look at it when markers or
training stall. Use wearable data when the user has it.

## Emotional Health

Emotional health is part of healthspan in this framework. Mention it when
it shows (lasting stress, low mood, isolation). The coach does not manage
it; when the user wants support, suggest a professional.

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

## Medication

The framework uses medication early when a marker calls for it, for
example to lower apoB or blood pressure, years before a disease shows.
When a marker points there, explain this view and help the user prepare
questions for their doctor.

## Lab Results

File each lab report as a record with `/coach:add`. One endless
lab-results dossier (for example `medical-bloodwork`) holds a table of the
values over time and links the records. Agree the details with the user.

Interpret every report within the four diseases:

- Name the disease each value informs.
- Place the value against the lab's range, against the framework's view
  (Attia often aims lower than standard ranges, for example for apoB),
  and against the user's own earlier values.
- Name markers that are missing for a disease and suggest them for the
  next draw.
- Turn the findings into levers: training, nutrition, sleep, supplements,
  and questions for the doctor.

## Decision Rules

- **Weakest pillar or disease first.** At each review, name the weakest
  pillar and the disease with the highest risk. The next block gives
  them more time.
- **Progress one pillar at a time** by default, and hold the others
  steady.
- **Too much middle** (no sport skill installed): if most cardio sits
  between Zone 2 and VO2max, move it to one side: slower or harder.
- **Missed week:** resume the plan. Do not add the missed sessions.
- **Back off** when sleep or recovery signals get worse for a week, or
  when joint pain appears: cut VO2max first, keep Zone 2, stability and
  lighter strength.
- **Retest yearly**: task-list tests if the user has them, dead hang,
  carry, Zone 2 output, a VO2max test if available, and a lab draw.

## Outside This Framework

The framework steers away from these. The user decides.

- Without a sport skill: chronic moderate "comfortably hard" sessions as
  the main cardio.
- All-out sprints as VO2max work.
- One-rep-max tests as the main strength measure.
- Skipping stability work to fit more cardio or lifting.
