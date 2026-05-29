# gym-coach-skill

A Codex Skill for personal strength-training coaching. It focuses on a single-session loop: plan today's workout, log the completed training, summarize performance, and update exercise history for better future recommendations.

This is not a general fitness Q&A bot. It is a Fitness Coach Agent for strength training, hypertrophy, and fat-loss training sessions.

## V1 Scope

The first version supports:

- Initializing a user training profile
- Planning workouts from requests like "train chest today", "train back today", or "train chest and shoulders today"
- Recommending working weights from exercise history
- Logging completed exercise weights, reps, and sets
- Summarizing total volume, best performance, and next-session suggestions
- Updating exercise history automatically

V1 does not include long-term periodization, diet planning, body-weight management, sleep analysis, recovery scoring, body-fat analysis, medical advice, injury diagnosis, or rehabilitation programming.

## Structure

```text
.
├── SKILL.md
├── agents/
│   └── openai.yaml
├── references/
│   ├── equipment_library.json
│   ├── exercise_library.json
│   ├── progression_rules.json
│   └── workout_templates.json
└── scripts/
    └── fitness_log.py
```

## Data Storage

Workout data is not stored in this Skill repository. By default, it is stored at:

```text
~/.codex/data/gym-coach-skill
```

Override the data directory with:

```bash
export GYM_COACH_DATA_DIR=/path/to/data
```

The data files are:

- `profile.json`: user training profile
- `exercise_history.json`: exercise history records
- `sessions/<session_id>.json`: individual workout sessions

## CLI Usage

Get the user profile:

```bash
python3 scripts/fitness_log.py profile get
```

Create or update the user profile:

```bash
python3 scripts/fitness_log.py profile set \
  --goal hypertrophy \
  --environment gym \
  --training-mode machine_freeweight
```

Create a workout session:

```bash
python3 scripts/fitness_log.py session create \
  --focus chest,shoulder \
  --plan-json '{"warmup":[],"main":[],"stretch":[]}'
```

Record completed workout results:

```bash
python3 scripts/fitness_log.py session record \
  --session-id 2026-05-29-chest-shoulder \
  --input-file /path/to/workout-result.txt
```

Get a session summary:

```bash
python3 scripts/fitness_log.py session summary \
  --session-id 2026-05-29-chest-shoulder
```

Get exercise history:

```bash
python3 scripts/fitness_log.py history get --exercise dumbbell_bench_press
```

## Workout Log Format

Block format:

```text
Dumbbell Bench Press
20kg
12 10 9 8
Shoulder Press
15kg
10 10 8
```

Slash-separated format:

```text
Dumbbell Bench Press / 20kg / 12 10 9 8
Shoulder Press / 15kg / 10 10 8
```

Chinese exercise names are also supported when they exist in the exercise library aliases.

## Skill Invocation

Example:

```text
Use $gym-coach-skill to plan today's chest and shoulder workout and log my results.
```

Another example:

```text
Use $gym-coach-skill. I want to train back today, then record my completed sets after the workout.
```
