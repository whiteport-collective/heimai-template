---
tool: worker-scaffold
used_by: [all]
skills: [create-worker]
tools: [heim/heim-floor, heim/capability-lint]
needs: Python 3.10+; ffprobe, when installed, to measure a film's minutes in check
packages:
  mac: [brew:ffmpeg-full!link]
  windows: [winget:Gyan.FFmpeg]
version: 0.2.0
---

# worker-scaffold

Makes a worker from the template, and checks a filled order against a worker's order form before the worker starts. A worker is `workers/<name>/` in an agents source, a specialized domain agent with no why of its own which any agent may call ([agent layers](../../../../../../../../.heimai/tasks/ways-of-working/agent-layers.md)). `new` writes its five files from `templates/worker/`; `order` gives an older worker the order form it lacks; `check` is what runs before a worker starts. The skill that says when and why: [create-worker](../../skills/create-worker/SKILL.md).

## Commands

```bash
python agents/heim/tools/worker-scaffold/worker.py new resolve-editor --model haiku --tools resolve --used-by viska
python agents/heim/tools/worker-scaffold/worker.py new resolve-editor --model haiku --tools resolve --used-by viska --yes
python agents/heim/tools/worker-scaffold/worker.py new story-cutter --model fable --max-turns 40 --source own --yes
python agents/heim/tools/worker-scaffold/worker.py order develop-now --yes
python agents/heim/tools/worker-scaffold/worker.py check develop-now <the filled order>
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/worker-scaffold/worker.py`.

**`new <name> --model <m>`** takes `--max-turns N`, `--skills a,b`, `--tools a,b`, `--used-by a,b` and `--source`. It writes `workers/<name>/` with `worker.md`, `prompt.md`, `order.md`, `test.md` and `references/examples.md`.

- **The name** is kebab-case English, the domain or channel and the action: `resolve-editor`, `instagram-reader`, `develop-now`. One word alone is refused.
- **The source** is where the worker goes. Default: the agents source this tool lives in (`agents/heim`, HeimAI's own, which every Heim gets), and in a Heim, where the tool runs from a synced copy (its folder has `.source`), the Heim's own source, so a worker made there lands in the repo it was made for (Mårten, 2026-12-17). A Heim's own worker goes in its own source: `--source own` reads the floor plan's agents folder and `own_source:` (default `local`), so it lands in `agents/local/workers/<name>/`. Any other folder can be given as a path. The template is the source's own `templates/worker/` when it has one, else the one beside this tool.
- **The model:** `max_turns:` is written when given. On an expensive model (`opus`, `fable`) without `--max-turns`, it is written as `[needed]`, since a worker fences an expensive model with a ceiling on its steps.
- Without `--yes` it prints the tree, the filled `worker.md` front matter and the `[needed]` markers, then `Nothing written: add --yes to write it.`
- With `--yes` it writes the five files, prints `wrote` per file, writes one line in `.heimai/made.log` (`<date> worker.py new worker <path>`), prints each `[needed: …]` still in the files, and ends with the structure check: capability-lint on the new worker.
- If `workers/<name>/` exists, it refuses in both modes and names what is there.

**`order <worker>`** writes `order.md` from the template into a worker that has none, with the same dry run, `--yes`, never-overwrite, `made.log` line (`worker.py order order form`) and structure check.

**`check <worker> <filled order>`** reads the worker's `order.md` and the filled order's `order:` map. `<worker>` is a name in the source's `workers/`, or a worker's folder. It refuses when:

- a key in the order is not a field in the form: the ordering agent adds nothing;
- a required field is missing or empty;
- a value breaks a limit: `max_chars` (the characters of the value), `one_of` (each value is one of the list), `format` (the extension of each path or URL), `max_mb` (the file's size, or a number given as the value), `max_minutes` (the length of a film or recording: a `.wav` read by Python itself, anything else by `ffprobe` when it is installed, or a number given as the value).

A size or a length it cannot measure (the path is not a file here, or no `ffprobe` for a film) is printed as `? … not checked` and does not refuse the order: the worker sees it in its own run. A path is found from where the command runs, then beside the order file.

## The order form: `order.md`

Front matter in a small YAML shape, then a short body for the agent. The agent reads the form and fills it; it adds nothing.

```yaml
---
lang: en
worker: linkedin-poster            # the worker's folder name
fields:
  text:
    what: The post's text, in the person's words as they approved it   # one line the agent reads
    required: true
    max_chars: 3000
    source: "LinkedIn's limit on a post"                  # where the limits come from
    date: 2026-12-10                                        # when they were read there
  video:
    what: The film to post, as a path to the file
    required: false
    format: [mp4]
    max_minutes: 10
    source: "the person, 2026-12-10: a video on LinkedIn is at most 10 minutes"
    date: 2026-12-10
  audience:
    what: Who sees the post
    required: true
    one_of: [anyone, connections]
    source: LinkedIn's post settings
    date: 2026-12-10
---
```

- **Each field** has `what` (one line) and `required` (`true` or `false`), and may have the limits `max_chars` (a whole number), `max_minutes` and `max_mb` (numbers; MB is 1024 x 1024 bytes), `format` (a list of extensions) and `one_of` (a list of values). Nothing else.
- **A field with a limit** has `source` and `date` (`YYYY-MM-DD`). One `source` covers the field's limits; when they come from different places, name each in it.
- **The field names** are lowercase letters, digits and `_`.
- **The YAML shape** is block maps by two-space indentation, `[a, b]` or `- a` lists, plain or quoted values, `|` or `>` for longer text, and `#` comments. Quote a value that holds `: ` or ` #`. `capability-lint` checks that every worker's `order.md` parses in this shape (`worker-files`).

The examples above show the shape; check the real limits at their source before you copy one.

## A filled order

The `order:` map in the front matter of the handover to the worker (`handover.py new --handoff --to <worker>`), one key per field. Only `order:` is read; the handover's other keys are its own. A `.yaml` file with `order:` at the top works too.

```yaml
---
to: linkedin-poster
order:
  text: |
    Three things we learned building the boat-hire site this autumn.
  video: films/autumn-cut.mp4
  audience: anyone
---
```

## Exit codes

`new` and `order`: 0 printed or written, 1 refused because it exists, 2 on an error (a bad name or model, no template, no worker). `check`: 0 the order passes, 1 refused with each reason, 2 on an error (no worker, no `order.md`, a form not in the shape, no order file).
