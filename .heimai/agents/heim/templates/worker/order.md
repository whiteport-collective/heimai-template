---
lang: en
worker: {{name}}
fields:
  # One entry per field the worker can handle. The ordering agent fills these and adds nothing.
  # Each field has:
  #   what       one line the agent reads: what goes here
  #   required   true or false
  # and, where the worker or the channel has one, its limits:
  #   max_chars    the most characters in the value
  #   max_minutes  the longest a film or a recording given as a file may run
  #   max_mb       the largest a file may be, in MB (1024 x 1024 bytes)
  #   format       the file extensions allowed, as a list: [mp4, mov]
  #   one_of       the only values allowed, as a list
  # A field with a limit also has:
  #   source     where the limit comes from (a platform's help page, a decision, a person)
  #   date       when it was read there, YYYY-MM-DD
  # Example, a film for a LinkedIn post (check the real limits at the source before you copy it):
  #   video:
  #     what: The film to post, as a path to the file
  #     required: true
  #     format: [mp4]
  #     max_minutes: 10
  #     source: "LinkedIn's video rules, as the person read them"
  #     date: 2026-12-10
  request:
    what: "[needed: what the agent writes here, in one line]"
    required: true
---
# {{title}}: the order form

The fields {{title}} can handle, and nothing else. An agent that orders work from it reads this form and fills it as well as it can: each field's `what` says what goes there, and its limits say what fits. It adds no field of its own.

A filled order is the `order:` map in the front matter of the handover to the worker, one key per field:

```yaml
order:
  request: "the value"
```

Before the worker starts, `worker.py check {{name}} <the filled order>` refuses an order that has a field not in this form, lacks a required field, or has a value beyond a limit.

[needed: anything the ordering agent must know to fill the form well, in a few lines, or remove this line]
