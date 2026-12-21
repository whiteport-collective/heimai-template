---
lang: en
worker: develop-now
fields:
  # The shape: tools/worker-scaffold/tool.md, "The order form". Each limit has its source and date.
  request:
    what: The change, in the person's own words (translated into English), said in a few sentences
    required: true
    max_chars: 1000
    source: "decision 57: a now-request is said in a few sentences; 1000 characters is this form's reading of that"
    date: 2026-12-10
  done_means:
    what: What done means, plain enough that a reviewer can see it is met
    required: true
    max_chars: 500
    source: "idun-now.md step 2: a now-request has what done means plain"
    date: 2026-12-10
  feature:
    what: The one feature the change is in, as its project folder's name (decision 21)
    required: true
  repo:
    what: The repository the change is built in, as its name (HeimAI-Dev, or the Heim's own repo)
    required: true
  session:
    what: "The session that asked, as <repo>:<path to its session file>, so Idun can answer it there"
    required: true
  thread:
    what: The thread Idun documented the change in before sending it, as its path
    required: true
  point:
    what: The point in that thread, in its own words, with (now) in it
    required: true
---
# Develop Now: the order form

The fields [Develop Now](worker.md) can handle, and nothing else. Idun fills them when she sends a now-request ([idun-now.md](../../../../../../../../.heimai/paperclip/idun-now.md), steps 3 and 4): after she has judged it small, documented it and written its point. The asking agent's handover gives her `request`, `done_means` and `session`; she adds the rest. She adds no field of her own.

A filled order is the `order:` map in the front matter of the handover to Develop Now, one key per field. Before it starts, `worker.py check develop-now <the handover>` ([worker-scaffold](../../tools/worker-scaffold/tool.md)) refuses an order with a field not in this form, a required field missing, or a request or a done-means beyond its length. A request that does not fit in a few sentences is not a now-request: it goes to the build order as ordinary work (decision 57).
