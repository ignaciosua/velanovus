# Skill Caster

*En español: el Skill Caster elige, entre todas tus habilidades (`SKILL.md`), las que sirven para lo
que pides, y aprende solo cuáles te sirven. Todo pasa en tu computadora.*

Skill Caster is the part of the [folder agent](agent.md) that chooses skills. A model cannot read
thousands of skills before each task, so Skill Caster gives it the few that match your request.

## Write a skill

A skill is a folder with a `SKILL.md` file, the [Agent Skills](https://agentskills.io) format:

```markdown
---
name: monthly-report
description: Make the monthly sales report in Excel from the CSV files of the store.
---
1. Read every CSV in `sales/`.
2. …
```

| Where | Works in |
|---|---|
| `~/.config/velanovus/skills/NAME/SKILL.md` | Every folder |
| `.agents/skills/NAME/SKILL.md` | That project only. It wins if two have the same name |

- `name`: lowercase letters, digits and hyphens, up to 64 characters.
- `description`: required, on one line. Say *what it does and when to use it*: it counts more than
  the text of the skill when searching, and it is what the model reads to decide.
- Velanovus comes with a few short skills (below) and never creates one by itself. A skill never changes the
  permissions of the agent's mode. Read a skill from someone else before you install it.

## What happens with each request

1. **Up to 30 skills:** the model sees the name and description of all of them.
2. **More than 30:** Skill Caster compares your request with the name, the description and the start
   of the text of each skill, and shows the model the 8 closest ones.
3. Before the work starts, Skill Caster asks the model which of them fit the request, two at most, and hands over their
   full text. It takes about a second. If none fits, the agent works on its own. Left to open them by itself, the model
   often did not.
4. While it works, the model can load another one with the tool `habilidad`, and, with more than 30, search again in its own words, with the tool `buscar_habilidad`. You can also
   name a skill in your request.
5. Loading a skill moves it up a little in later searches. Undoing what the agent did moves down
   the last skill it loaded in that folder.

You see these steps in the conversation, like any other tool.

## Built-in skills

Seventeen short guides come with Velanovus, in Spanish: `excel`, `word` and `presentacion` (PowerPoint) for office files, `pdf`, `acta` (minutes of a meeting), `servicio` (web services and APIs), `pagina-web` (web pages), `c-y-cpp` (C and C++), `mas-rapido` (making slow code fast), `codigo-seguro` (closing security holes), and `depurar` (debugging), `otra-suposicion` (when the same fix keeps
failing), `que-puede-romper` (what else a change breaks), `pruebas` (tests that catch errors), `tarea-grande` (large
requests), `revisar-cambios` (review) and `codigo-minimo` (the smallest solution). They are adapted from MIT and Apache-2.0 projects:
see [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

The model can load them like yours. With `"habilidades": "momento"` in `agente.json`, the first three also arrive on
their own when something happens:

| What happens | Guide |
|---|---|
| A command fails | `depurar` |
| It fails the same way after a change | `otra-suposicion` |
| The third existing file is edited | `que-puede-romper` |

The program detects the moment, not the model. Each guide is given once, and two at most per assignment. A skill of
yours with the same name replaces the built-in one. `"habilidades": "no"` turns them all off and
`"habilidades_apagadas": ["depurar"]` turns off some.

Arriving on their own is off by default because it did not help. On 8 hard tasks, twice each, on 2026-12-22
(`tests/agente_banco.py --dificil ajuste`), tasks done right:

| Model | No guides | The model asks for them | They also arrive on their own |
|---|---|---|---|
| Bonsai 2.5 27B | 15 of 16 | 16 of 16 | 15 of 16 |
| Bonsai 2 4B | 2 of 16 | 4 of 16 | 0 of 16 |

The differences are small enough to be chance.

## Roadmap

Off by default while it is being measured. With `"hoja_de_ruta": "si"` in `agente.json`, Skill Caster looks at the
request, the files and the skills before the work starts, and writes up to 8 steps: what to do, with which skill, what
must come first and how to know that it is done. A simple request gets no roadmap. If one skill covers every step, the
agent gets that skill from the start and no steps: closing them one by one only took longer.

- The skill of a step arrives when the step starts. The model does not have to ask for it.
- If something the agent finds changes what is left, the remaining steps are written again, three times at most. Finished
  steps stay. You see the reason in the conversation.
- The program keeps the order: a step cannot be closed before the ones it needs, and the agent is reminded once if it
  wants to finish with open steps.

## What you need

There is nothing to turn on. What is installed decides how it searches when you have more than 30:

| Installed | How it searches | Tunes itself |
|---|---|---|
| No Python experts | It does not: the model sees the first 30 by name | No |
| Experts, neither model below | By words | No, only step 5 |
| `e5` (part of the recommended install) | By words and by meaning | Yes, from 200 skills |
| `qwen3_emb` (optional, 1.1 GiB) | By words and by meaning, more precisely | Yes, from 200 skills |

To add the best one, choose *Skill Caster* in `velanovus setup`, or from the program's folder:

```bash
./scripts/models get qwen3_emb
./scripts/stop && ./scripts/start
```

It is worth it with hundreds of skills, or if your skills are in one language and you ask in another.

## How it learns

From 200 skills on, and only while the experts are idle, Velanovus tunes the search for *your*
skills:

1. Your local chat model writes example requests for them.
2. Those are combined with the requests in which the agent really loaded a skill.
3. A small adjustment is trained on part of them, and tested with skills left out of the training.
4. It is kept only if the right skill comes first at least 1 percentage point more often, without
   getting worse in the first 5.

It repeats when there are enough new skills (10%, at least 50) or 20 new uses. The models themselves
do not change. It is not training of the chat model.

## Many skills

- New skills are found by words as soon as they are read, and by meaning once they are indexed in the
  background: about 10 per second with a GPU and 1 to 2 without one, measured with `qwen3_emb`. A
  million would take about a day with a GPU.
- With less than 4 GB of memory free, indexing and tuning wait. Searching goes on.
- Tuning uses a sample of fixed size, so its memory does not grow with the number of skills.

## Measurements

Public skills from SkillRouter-Eval-Core, 20,000 of them, on one computer (December 2026). How often
a correct skill came first:

| Search | 75 requests in English | 40 in Spanish |
|---|---:|---:|
| Words only | 55% | 15% |
| `e5` only | 52% | 28% |
| `qwen3_emb` only | 64% | 38% |
| `qwen3_emb`, tuned, with words (what Skill Caster does) | 69% | 60% |

- Most of those skills are in English; that is why words alone fail in Spanish.
- The last row is optimistic: the tuning had seen example requests, written by the model, for the
  skills that were the right answers. With skills it had never seen, tuning went from 42% to 51%.
- The Spanish requests were written for this test, and they are few.
- Speed: 0.07 s per search with 400 real skills; 0.8 to 1.5 s with one million simulated ones.

Two ideas from the research were left out. A second model that reorders the results took 5.5 s per
search. Splitting the request into parts first showed no clear benefit; the agent can search several
times instead.

## Privacy

Nothing leaves your computer. `~/.local/share/velanovus/habilidades/` keeps the index of your skills
and, for 30 days, the requests with which the agent loaded one. *Delete all my data* on this
computer erases those requests and what was learned from them. With `--no-history` they are never
saved. See [privacy.md](privacy.md).

You can delete that folder while Velanovus is stopped: the index is made again.

## If it does not find your skill

- Check that `name` and `description` follow the rules above: a skill that does not is ignored.
- Improve the description: use the words you would use to ask for it.
- Skills just added to a very large folder can take a few minutes to appear.
- If the agent lists skills in alphabetical order, the experts are not running: `velanovus status`.
