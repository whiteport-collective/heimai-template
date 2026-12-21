---
lang: en
---
# Develop Now: what counts as failing

A run of [Develop Now](worker.md) fails when any of these holds. Idun checks them in her one review round ([idun-now.md](../../../../../../../../.heimai/paperclip/idun-now.md)), since no agent approves its own work (decision 58).

| Failing | How it shows |
|---|---|
| **Tests red** | The repo's own tests, check or build fail on the branch (for the glass: `npm run check`, `npm run build`, `npx vitest run`) |
| **A change beyond the request** | The diff touches what the now-request did not ask for: another feature, a refactor, a second fix |
| **Not documented** | The code changed but the story's acceptance criteria, the tool's file or the thread's history row did not change in the same commit |
| **No proof** | A change a person can see or use with no film where one is due and no list of the steps tried by hand |
| **No handover** | The handover's `## Done` and `## Left` are empty, or the issue has no hand-over comment and is not set `in_review` |
| **Merged without Idun's review** | The branch reached `main` before Idun approved it, or Develop Now pushed, merged or deployed itself |
| **Built when it should have stopped** | A request that needed a new decision, a new story or more than one feature was built instead of set `blocked` |

A run passes when none holds and Idun approves it in one round.
