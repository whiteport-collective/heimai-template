# Where the business stands, and where it is going

Steps 0.5 and 0.6 of the dialog. There is no level too low for a policy: a business can stand anywhere from 0 to 5, and the policy adapts to it. What changes with the level is what the policy must hold and what authority is released. Heim's own goal is level 5 for every user.

## 0.5 The level today and the target

**Infer the level silently** from how the person talks about their work; never ask them to pick a number.

| What they say | Level |
|---|---|
| "We use ChatGPT; Copilot helps us write" | 0–1 |
| "Everyone uses the same tools, with a shared setup" | 2 |
| "Our agents carry tasks end to end; we check the result" | 3 |
| "Agents own the delivery; we handle the exceptions" | 4 |
| "Anyone can describe something and agents build it" | 5 |

Then four questions for the person who decides, one at a time. They are management decisions, not technical ones.

1. **The level:** "From what you describe, I would place you at level X, [what it means]. Does that match how you see it?" Listen for nuance: different teams at different levels.
2. **The target:** "Where do you want to be, by when, and what drives it?"
3. **What changes:** "Going from X to Y changes how decisions are made and what people may do on their own. What are you prepared to change, and what is off the table?" This shows the real constraint.
4. **The owner:** "Who is personally accountable for getting there?" If it is someone not in the conversation, the commitment needs their own yes.

**Tailors:** framework, Maturity: the level today, the target with its date and driver, what changes, what stays protected, the adoption owner and who confirmed it, with the date.

## What the level asks of the policy

| Today → target | What the policy must hold |
|---|---|
| 0–1 → 2 | The lean set: principles, tools, data, incidents. Shared tools on the business's own accounts are the first step |
| 2 → 3 | The whole policy, before agents carry work end to end |
| 3 → 4 | The whole policy, an authorization profile per agent and the agentic risk score |
| 3, already running | The same, plus a gap check of the agents already in use |
| 4 and up | A targeted review of what the agents may do, rather than a first setup |

## 0.6 The level-up plan

For each level between today and the target, one at a time:

1. Describe the level in plain words (below).
2. Ask: "What would have to be different here to work this way?"
3. Probe: "Who has the authority to approve that change today?"
4. Write down what changes, who owns it, who must grant the authority, and by when.

- **Level 2:** everyone uses the same tools with the same setup; shared instructions; a basic policy for what AI may and may not be used for.
- **Level 3:** agents carry a task end to end; a person defines what should happen and checks the result. People approve results, not each step.
- **Level 4:** agents own the delivery; people write what should exist and what success looks like, and handle architecture and exceptions.
- **Level 5:** anyone in the business can take an idea, work it through with an agent and put it into use within the guardrails. The constraint becomes describing it well enough for agents to build it safely.

**Tailors:** framework, Maturity, one section per level: what the level looks like for this business in its own words, the changes (what, owner, authority, when), the authority grants (permission, from, to, condition), the known blockers, and who signed it off.

**Common blockers,** to name aloud when they show: from 1 to 2 nobody owns the decision to standardize; from 2 to 3 trust, people cannot let go of checking every output; from 3 to 4 describing precisely what is wanted; from 4 to 5 leadership releasing the authority to deploy.

**Authority is released one step at a time,** each step only when it has a guardrail with an eval that shows it holds. Money, credentials and permissions, sending or publishing in someone's name, and an agent approving its own or another agent's work stay with people at every level.

## What the risk band changes

From the agentic risk score (step 3.5), for anything configured from the policy:

| Band | Before an agent runs live |
|---|---|
| Low | The defaults as written |
| Moderate | A named approver per agent; outbound data controls; the kill switch tested |
| High | All of Moderate, plus a named pre-deployment approver and sign-off date in the agents file; no live action before that sign-off; the kill switch and prompt injection defence built first |
