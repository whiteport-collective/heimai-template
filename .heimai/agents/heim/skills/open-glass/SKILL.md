---
name: open-glass
source: heim
used_by: [saga, freya, mimir, idun, viska, hugin, munin]
tools: [heim/tools/open-glass/tool.md, heim/vscode-browser]
guardrails: [heim/guardrails/document-before-development.md]
decided: (Mårten, 2026-11-14)
version: 0.1.0
---

# Open Glass: show the person what you have done

**What:** after a piece of work, the agent shows it to the person in the glass itself, step by step, and the person replies under each step. **Why:** the person should see the result where it lives, not read a report about it, and respond while looking at it (Mårten, 2026-11-14, translated: "Then you can show a link in the chat, or automatically open what you want to show me"). It is also how the agent checks its own work: it drives the glass and looks at the result before anyone else does.

## When

- A story, a fix or a change that someone sees is built: show it before reporting it done.
- The person asks "show me" ("visa mig"), or the work is in a branch waiting for their look (build in a branch when unsure, then show it).
- Every check of your own work in the interface: navigate, light it up, take a screenshot, look at it, and fix before showing.

## How

1. **Check it yourself first** with the VS Code browser ([vscode-browser](../../tools/vscode-browser/tool.md)): open the page, look at the screenshot, fix what is wrong. Never show something you have not seen.
2. **Write a tour** in the person's own Heim, `tours/<YYYY-MM-DD>-<name>.md`, in the format and with the addresses in the tool ([open-glass.md](../../tools/open-glass/tool.md)). One step per thing to look at, in the order the work happens; each step says in a few lines what the person sees and why, in their own words, never a list of files. A tour that serves only this session (a to-do list, a walk through today's work) names the session (`· session <session-id>`) and is linked from the session file's `## In progress`, so it shows in your glass and nobody else's.
3. **Light up the exact thing:** the element (`ui`), the words (`text`) or the area in a file (`region`). Check every step in the browser: the page loads, the light falls on the right thing.
4. **Commit and push the tour** (to the branch the work is in), then give the person the link to step 1 in the chat, or open it for them.
5. **Read the replies** in the tour file (`> <login>, <date>: …` under each step) and act on them: a reply is feedback, handled as in a feedback round.

## Never

- A tour that points at something that is not there yet: every step is checked first.
- Health, money or other private data lit up in a business's Heim: tours live in the person's own Heim.
- Writing the person's reply yourself. A test reply is marked as a test and removed with a new commit.
