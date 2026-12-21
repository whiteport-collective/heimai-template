# A business's Heim

From a confirmed inventory to a Heim where the business's people can start working with their agents. For one person that is a few files and a handover; for an organization it is a sequence of phases, each ending with a gate the person can see. Understand before building: each phase informs the next, and skipping ahead produces wrong decisions.

Start from the confirmed summary and do not reopen what it answered. Scale to the business: a two-person studio never gets enterprise ceremony, a department never gets a flat folder.

## 1. Understand the business

What it does and for whom, who the people are (roles, how at ease they are with these tools), how the work runs today and where it hurts, what agents should take over, and how it relates to whoever runs the setup (client, partner, internal). Read the room on depth: a small studio needs five sentences, a department a page. It is written as the Heim's first documents once the Heim exists.

**Gate:** the person confirms that it is accurate.

## 2. The Heim

- **The repo:** the business's existing repo, or a new one under the business's own GitHub account or organization, private unless the person says otherwise. **Keep the repos few:** split a Heim into another repo only where access demands it (a team part everyone shares, an admin part for those invited); every repo has its own access to keep track of.
- **The glass:** the `HeimAI Glass` app installed on the business's account or organization for the Heim's repos, or the Heim is missing from everyone's glass ([setup step 8](../SKILL.md#the-setup-built-from-the-inventory)).
- **The floor plan and folders:** `heim-scaffold create --kind business`, dry first; it writes `.heimai/heimai.yaml` (`heimai: 2`), `AGENTS.md`, the users folder and its template, the sessions folder and the inbox, and never overwrites. The Heim's folders lie in `.heimai/`, so an existing code project's own files are never touched. A person's own Heim that becomes a business's: `heim-scaffold set-kind business`, not a new scaffold. The client's Heim is then named, described and given its language and organization in the same run: `set-kind business --name … --description … --language sv --organization … --yes`, never by editing the floor plan; a brand or part with its own brief is `heim-scaffold sub-heim`, which lies beside `.heimai/` (never inside it).
- **The logo:** found and set when the Heim is made, so the Heim shows with it in everyone's Heim menu from the first day (Robin's first run, 2026-12-05: SoMe Agency showed without one). See [The logo](#the-logo).
- **A part the client has no name for** (a camp school, a shop) gets the client's own word as a working name, for the folder and the heading, and the brief records it: a `decide.yaml` entry and one open question ([brief](../../brief/SKILL.md), What the brief records); never an invented brand (test 1 gap 10).
- **What it inherits and wakes:** the agents the business needs (`agents:` in the floor plan); the sync copies them and what they use, after a yes.

**Gate:** an agent starts in the Heim and finds it (`heim-status` shows it as expected).

### The logo

Mårten, 2026-12-05 (translated): "no logo; perhaps we should add that it finds a logo for the project."

1. **Look in the brand folder first** (`brand:` in the floor plan, else the folder named `brand` or `NN-brand`), and in what the business already gave you: a file named `logo` or after the business, an SVG before a PNG, the mark alone (square) before the wordmark where both exist.
2. **Else the business's site:** its own logo file, or the `<link rel="icon">` or `apple-touch-icon` when the logo is a wide wordmark that would be unreadable at menu size (24 to 32 pixels). Take it only from the business's own site, never an image search.
3. **Save it** in the brand folder as `logo.<ext>` (`03-brand/logo.svg`), with a line in the brand folder's README on where it came from, and **set `logo:`** in the floor plan: `heim-scaffold create ... --logo 03-brand/logo.svg`, or the key written by hand in a Heim that exists. The path follows the floor plan's rule ([heimai-yaml.md](../../../../../../../floor-plan/heimai-yaml.md#a-heims-logo)).
4. **None found:** ask for it at setup, in one line, and when it is not in hand (the client has only an old one, or none) say so, leave `logo:` unset and write it as an open point in the Heim's thread and in the brief's Open Questions; the Heim shows a house until it has one (test 1 gap 12). A person's own Heim always shows HeimAI's avatar, so it needs none.

## 3. Governance, when wanted

**The policy starts by itself** when the Heim becomes a business (`set-kind business` runs `governance-init`, status *in progress*, from the Heim default); what needs a business signal and a yes is the dialog that tailors it and the approval. The [governance skill](../../governance/SKILL.md) owns the whole of it. **The policy follows the Heim's language:** `governance-init` writes English (`lang: en`); in a Heim in another language, translate the files and set each `lang:` as the governance skill says, unless the person leaves it in English (test 1 gap 5). The business's policy has one source Heim, usually the one it already works in; its other Heims point to it.

**Gate:** the business's approver has read the framework at an agreed milestone, or the status says in progress and the handover says what is left.

## 4. How agents and capabilities are organized

Record the business's own decision, and why, in its policy's skill governance section, or in the Heim's decisions when it has no policy: flat for a small business, by department or team for a larger one (who owns which skills, who may change them). Three lines is enough. It is a decision about ownership, not a technical preference.

## 5. The business's own agents

Reuse Heim's agents first. An agent of the business's own only where a work area needs one, built with [manage-capabilities](../../manage-capabilities/SKILL.md) in the business's own source folder, never inside `agents/heim/`. For non-technical people, a short guide in the business's language: which agents exist and what each does in their terms, how to give them work, what they never do without asking, where things are, who to ask.

**Gate:** each agent starts and does its main task.

## 6. People

[add-person.md](add-person.md) for each person, owners and admins first. The access maps (`people-access-map.md`, `repo-access-map.md` from the Heim templates, filled from `github access-map`) once there is more than one person.

**Gate:** each person can start an agent and complete a real task.

## 7. Infrastructure last

Anything realtime or always on (the Lighthouse, scheduled automations) comes last and is optional: what it supports must exist first, and when the business has a policy, it is configured only from approved sections.

## Hand over

To the agent the first real work belongs to, usually Saga for the brief, with the confirmed summary under `## Done` and the first step under `## Next`.
