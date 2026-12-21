---
name: show-logins
source: heim
owner: idun
description: Shows a person's logins in the browser the agents use, every service they have in their work in a tab of its own, and says which are signed in, which are not and which have dropped out since the last time, so the person can sign in where it is needed. Use when someone says "visa login för Robin", "visa inloggningarna", "show logins", "which accounts are signed in", or before a publishing or reading round that needs a profile.
used_by: [idun, viska]
version: 0.1.0
tools: [heim/logins]
lang: en
---

# Show logins

The agents post and read through browser profiles, one per person, signed in by the person and never by the agent. A profile that has dropped out of a service stops a round silently. This skill puts every service of one person in front of them at once, in tabs, with one short table, so they see at a glance where to sign in (Mårten, 2026-12-20, translated: "then the agent opens its browser and opens all the services they have in their various tasks in separate tabs, then I can easily see which are not signed in and which have dropped out").

## When

- The person asks for it: "visa login för <name>".
- Before a round that will use a profile (publishing, reading), when the last check is older than a day or a run stopped on a sign-in page.
- After setting up a new profile, to show the person what is left to sign in to.

## How

1. **Find the person and where their profiles are.** The logins file in the owner's Heim (`lighthouse/logins.yaml`) names each person's profiles and services. The profiles live on the Lighthouse that runs them; when that is another computer, run the tool there (a session on that computer, or a Paperclip run there), never by opening a browser of your own: a fresh, empty Chrome shows nothing (Mårten, 2026-12-20: "När agenterna sätter gång egna tomma chrome fönster är det helt värdelöst").
2. **A person or a service not in the file:** say so in one line and propose the line to add (the profile and the services from their tasks: the channels of the Heims they work in, the tools their skills use); add it on their yes.
3. **Run** `logins.py show <person>`. It starts each profile visibly, opens a tab per service and judges each.
4. **Answer in one short table,** in the person's language: the service, ✓ signed in, ✗ signed out or ⚠ dropped, grouped by profile. Then one line with the action, naming the window and the service: "Logga in på Google i fönstret publicera på Macen."
5. **After they sign in,** run it again with `--no-open` and show the new table. Keep going one service at a time until it is all ✓, or they stop.

## Never

- Type a password or a code, press a sign-in or sign-out button, or accept terms: the sign-in is the person's ([confirm-before-writing](../../guardrails/confirm-before-writing.md)).
- Show a cookie's value, or keep a sign-in in a file. Sign-ins live in the browser and in Bitwarden.
- Sign in to one person's account in another person's profile: one profile per identity, so two accounts on one platform never share a browser.

## Done

The person has seen every service of theirs in its tab and a table that says which need them; what they signed in to shows ✓ on the next check.
