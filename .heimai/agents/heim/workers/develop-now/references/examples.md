---
lang: en
---
# Develop Now: examples

Made-up now-requests and what [Develop Now](../worker.md) did. They show the shape of a good run and of a right stop; they are not taken from any capability test.

## A label that says too little

**The request:** "The Save button on the settings page only says OK. Make it say Save settings, in English and Swedish." Done means: the button reads Save settings, and its Swedish string is in the language file.

**What it did:** cut `pc/hei-901` from `origin/main`, changed the one string key and both language files, added the line to the story's acceptance criteria and a history row in the thread, ran check, build and the tests (green), tried the page on localhost in the example Heim and listed the two steps it tried, wrapped the handover and set the issue `in_review`. It saw that the Cancel button had the same problem and named it in its comment as a note for Idun, without changing it.

## A request that was not small

**The request:** "Let a person choose their own colour theme for every Heim." Done means: a theme picker in the settings.

**What it did:** built nothing. A theme picker needs a design and a choice between ways, which no decision covers, so it wrote one comment saying why and set the issue `blocked`. Idun placed it in the build order as ordinary work.
