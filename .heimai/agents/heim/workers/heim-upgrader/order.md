---
lang: en
worker: heim-upgrader
fields:
  repo:
    what: The repo's checkout on this computer, as an absolute path
    required: true
  sources:
    what: The agents sources folder to sync from, as an absolute path (HeimAI-Dev's heimdocs/04-projects/agents-quarters/delivery/agents, or a released HeimAI's agents)
    required: true
  branch:
    what: The branch to work on; an existing one is brought up to main and continued
    required: false
  kind:
    what: Only when the repo is not yet a Heim, the kind the person chose for it
    required: false
    one_of: [private, business, project]
    source: "heim-scaffold's create, --kind"
    date: 2026-12-15
  name:
    what: Only when the repo is not yet a Heim, the Heim's name as the person said it
    required: false
    max_chars: 80
    source: "the glass's menu line, Idun's judgment"
    date: 2026-12-15
  language:
    what: Only when the repo is not yet a Heim, the Heim's language as a two-letter code
    required: false
    max_chars: 2
    source: "heim-scaffold's create, --lang"
    date: 2026-12-15
  remove:
    what: Paths beyond the old method's own folders that the person approved removing, one per line
    required: false
  keep:
    what: Paths the person said stay, one per line
    required: false
---
# Heim Upgrader: the order form

The fields Heim Upgrader can handle, and nothing else. An agent that orders work from it reads this form and fills it as well as it can: each field's `what` says what goes there, and its limits say what fits. It adds no field of its own.

A filled order is the `order:` map in the front matter of the handover to the worker, one key per field:

```yaml
order:
  repo: <dev root>/lindo/lindo-team
  sources: <dev root>/Heim/HeimAI-Dev/heimdocs/04-projects/agents-quarters/delivery/agents
```

Before the worker starts, `worker.py check heim-upgrader <the filled order>` refuses an order that has a field not in this form, lacks a required field, or has a value beyond a limit.

- **Ask the person before ordering** only what no source holds: a new Heim's kind and name, and a folder you are unsure is still used (`remove`, `keep`). The old method's own folders need no ask: decision 61 settles them.
- **Order when no session of that repo's agents is open,** or tell the person the merge waits for one to wrap: the branch moves the sessions folder an open session would write into.
