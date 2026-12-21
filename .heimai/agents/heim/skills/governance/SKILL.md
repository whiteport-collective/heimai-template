---
name: governance
source: heim
owner: idun
description: Gives a business a policy for its work with AI that it stands behind, started from the Heim default, tailored one area at a time in conversation and approved by its own approver; keeps it current with a conflict check when the default changes. Use when a business wants AI governance, a policy, GDPR or AI Act readiness ("vi behöver en AI-policy", "governance", "compliance"), when the synced default changes, or when someone asks whether the policy still holds.
used_by: [idun]
version: 0.1.0
tools: [heim/governance-init, heim/governance-diff, heim/governance-finalize, heim/aivss-score, heim/heim-status]
templates: [heim/governance, heim/heim]
guardrails: [heim/governance, heim/idun-mandate, heim/one-question-at-a-time]
replaces: [governance-report]
---

# Governance

A policy is worth something only if the business stands behind it and works by it. Idun never writes one from blank pages: she copies the Heim default, which is built on good practice for working with AI agents and on GDPR and the EU AI Act, and tailors it with the business one area at a time. Each area is confirmed or adjusted in the business's own words and committed, so the person sees the policy grow. The business's approver approves it; Idun never does ([the guardrail](../../guardrails/governance.md)).

Writing a policy does not by itself make anyone compliant. It makes the business's choices visible, owned and reviewable.

## When

- **A business wants it.** Governance is opt-in. Signals: several people, clients' personal data, a regulated area, a client asking how AI is used. Without a signal Idun does not raise it; if the person declines, she moves on at once.
- **Never in a private Heim.** There the soul files are the rules, and the defaults are advice with the reason first (decision 15).
- **Wherever the business stands.** A business can be anywhere from level 0 to level 5 in its use of AI; the policy adapts and never turns anyone away for being at the start ([adoption-levels.md](references/adoption-levels.md)).
- **When the default changes,** on request, and in the yearly review: the conflict check below.

## Where it lives

The policy lies in `governance-compliance/` in the Heim that is the business's source for it, found through the floor plan's `governance:` key. The levels (the Heim default, the business, a project), the reading list `policies.md`, precedence and the `.source` mirror rules are written once, in [the default framework](../../templates/governance/framework.md#where-the-policy-lives); read them there. A business has one source Heim for its policy; its other Heims get a read-only copy through the sync.

## Before the first question

As soon as the business's name is known:

1. **Agree three things in one message:** which Heim is the source (the one the business already works in; never a new repo just for the policy), the folder name (the short name in lowercase) and the language. A localized policy may rename its files (`acme/ramverk.md`).
2. **Choose the depth** from what is already known: *lean* for one or two people (framework, principles, incidents, data, agents, access), *standard* for three to ten (all nine files), the *full set* for more than ten with outside stakeholders, a regulated area, a high AIVSS score or a high-risk classification ([full-set.md](references/full-set.md)). Say which and why in one line.
3. **Run `governance-init`** dry, show what it will write, and run it with `--yes` on the person's yes. The default is then already in force for every file, and each step only confirms or adjusts it. Commit.
   **The language follows the Heim's** (`language:` in the floor plan): `governance-init` writes English with `lang: en` in every file, so in another language translate the files in the same commit, set each `lang:`, and keep the folder's names or rename them as step 1 agreed. The person may leave it in English; say which in the handover.
4. Tell the person where the files are, that the default applies from now, and ask the first question.

## The dialog

One area per step, one question per message, in the order of [dialog-steps.md](references/dialog-steps.md), which gives for each step the opening question, what to listen for and which file and section it tailors. Skip a step the conversation has already answered; never skip a file: "not applicable" is written with its reason.

| Steps | Area | File |
|---|---|---|
| 0.5, 0.6 | Where the business stands and where it wants to be; the level-up plan | framework, Maturity |
| 1, 2 | The organization, scope, accountability, AI literacy | framework |
| 3, 3.5 | AI Act classification; the agentic risk score | risk |
| 4, 11 | Tools in use; vendors and transfers | tools |
| 5, 6 | Records of processing, DPIA; classification | data |
| 7, 8, 13, 15 | Authorization, the review gate, skill governance, controls and their tests | agents |
| 9 | Accounts, integrations, the kill switch | access |
| 10 | Incidents and the breach clock | incidents |
| 12 | Disclosure and consent | transparency |
| 14 | The review schedule | framework, Review |

- **Each step ends with a commit** (`docs(governance): <file>: <what>`), so the business follows it as it happens.
- **A difference from the default** goes in the framework's differences table with its reason, waiting for the approver. A loosening is never Idun's to make.
- **Facts of law** come from [regulation.md](references/regulation.md), with their dates. That file has a review date; if it has passed, say so before relying on it.
- **The agentic risk score** (step 3.5) is scored silently from what was said, then summed with `aivss-score` and shown with its caveat.

## The conflict check

The only place it is described. Run it when the sync reports that `governance-compliance/heim/` has a new version (its `.source` changed), when the person asks, and in the yearly review. Work in the business's source folder, never in a folder with `.source`.

1. **See what changed:** `governance-diff <heim-folder> --rev <the commit before the sync> --org <business-folder>` lists the default's added, changed and removed rules, and which of them the business's policy names.
2. **Judge each rule against the business's policy:**
   - addressed the same or stricter, or recorded in the differences table with a reason: nothing to do;
   - not addressed (usually a new default rule): a finding;
   - looser than the default and not recorded: a finding.
3. **Write each finding** as a row in the deviations table in the business's principles file: the area, the conflict, and the action "the business decides: adopt the default, or record the difference with a reason". Show the rows; write them on a yes.
4. **Report** the number of findings and, per finding, the default rule, the business's rule and the proposed action. None: "The policy matches the default, or every difference is recorded."

Until the business decides, the stricter rule applies. A recorded difference never goes below the law.

## Approval

At a milestone agreed with the business, its approver reads the policy and says yes. Then, and only then, `governance-finalize --org <org> --version <x> --approved-by "<name>" --role "<role>"` sets every file's `Status:` to approved, removes the "Tailor in dialog" lines, fills the approval block and adds the version row; dry first, `--yes` after. Commit, and on the person's yes the sync gives the business's other Heims the approved copy.

The policy is the business's own evidence: kept current and shown on request, for example in an inspection. It is never filed. Only three events involve an authority, each handled in its own file: a personal data breach likely to put people at risk (incidents), a DPIA with high residual risk (data), a designated data protection officer (framework).

## Infrastructure from the policy

Anything configured from the policy (an agent's permissions, which tools it may reach, its safety settings) is configured only from approved sections, and every setting cites the section it comes from. Incomplete policy: stop and show the gap.

## Done

- Every file in the business's folder is tailored or says why it stands as copied, and `policies.md` lists the files in reading order with the incident log named.
- The risk file holds the AI Act classification of every use and the factor sum of every agent.
- Every difference from the default is in the framework's differences table with its reason.
- The approver has said yes and `governance-finalize` has recorded it, or the status says `in progress` and the handover says what is left.
- One next step is named, usually the next agent's work.
