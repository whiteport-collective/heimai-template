---
tool: thread
used_by: [idun, saga, freya, mimir]
skills: [handover]
tools: [heim/heim-floor]
needs: Python 3.10+
version: 0.1.0
---

# thread

Makes a thread and a field, so no agent writes a process file by hand. A thread is the plan for something that goes on: a process file in the folder of its field under the Heim's tasks folder (`<field>/<thread>.md`); a field is that folder with its `field.md`. The tasks folder comes from the floor plan ([heim-floor](../heim-floor/tool.md)): the first `tasks:` entry that is a folder, else the folder the entries share, else `.heimai/tasks/` (`tasks/` in a `heim: 1` Heim). The templates are in `templates/thread/` beside `tools/`. This is story 5.21 in the [PRD](../../../../../prd/prd.md) (AC6); *when* a thread is made is the session lines' (During): as soon as a product takes shape.

## Commands

```bash
python agents/heim/tools/thread/field.py new car --title "Car care" --about "The car and what it needs." --owner sam
python agents/heim/tools/thread/thread.py new car "Yearly inspection" --about "The car's inspection, booked once the steering play is fixed." --point "Book it" --point "Inspect it" --due 2027-01-31 --owner Sam --by Idun
```

In HeimAI-Dev, until the release, the path is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/thread/`.

**`field.py new <field>`** writes `<tasks>/<field>/field.md`: the front matter `field:` and `relations:` (`--owner` as `{who: <id>, as: owner}`), the heading, one line of what the field is for (`--about`), and an empty `## Threads`. `--title` is the name as shown (else the folder's name capitalised).

**`thread.py new <field> "<Title>"`** writes `<tasks>/<field>/<slug>.md` (the slug from the title, or `--slug`), and adds `- [Title](slug.md)` under `## Threads` in the field's `field.md`. A field with no `field.md` is refused with the command to make it. The field may also be given as `--field <field> "<Title>"`. A `--point` is `text`, `text | who` or `text | when | who`, so the owner of each point is set at the making; without a who the row says `[needed: who]`. The file is:

- the title, then one line: `Ongoing` or `Due by <date>` (`--due`), `Field: <field>`, `Owner: <owner>` (`--owner`, else the owner the field's card names; with neither the script says so and writes nothing, test 1 gap B);
- one paragraph (`--about`);
- **Facts**: what is settled and where it came from, one line each;
- **Points**: a table `Point | When | Who | Status`, one row per `--point`, each `open`; the **When** is a date or a condition, the **Who** an agent or a person. The points are actions in the Heim's language (`language:` in the floor plan);
- **History**: a table `Date | What | Note`, with its first row, the thread created (`--by`).

**`thread.py history <field> <thread> "<What>" [--note "<who or why>"] [--date YYYY-MM-DD]`** (test 1 gap E) adds a dated row, `| date | What | Note |`, after the last row of the thread's History table (a thread with no History gets one at its end; a `|` in the text becomes `/`). The thread must exist, or it exits 2 with the command to make it.

The agent keeps the thread up as the work goes: points added and split or marked done by hand, a history row for each step done (`history`), with why. A process that has a deadline and steps the runner follows adds the sections of [process files](https://github.com/whiteport-collective/HeimAI/blob/main/docs/reference/process-files.md) (Steps, If it is missed, Script) by hand in the content; the structure above is the script's.

**Languages:** what the person reads in the glass's menu and acts on is in the Heim's language: the field's and the thread's titles and the points. The paragraph, the Facts and the History are English, the agents' working language. The field's `field:` is its name as shown (the title, `--title`); the folder's name is its id.

Both print what they wrote and each `[needed: …]` the agent fills, with its line. They never overwrite: a file that exists is `skipped`. The names are the Heim's: a title in Swedish makes a plain ASCII file name.

## Exit codes

0 done (also when the file existed), 2 on an error (no Heim, the field has no `field.md`, a title with no letters).
