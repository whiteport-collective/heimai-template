# The dialog, step by step

For each step: the opening question, what to listen for, and the file and section it tailors. One question per message; follow the answer, and come back for what is missing. Every step ends with a commit. The law behind each step is in [regulation.md](regulation.md); steps 0.5 and 0.6 are in [adoption-levels.md](adoption-levels.md).

## 1. The organization

**Ask:** "Tell me about the organization: what it does, where it is based, and who decides."
**Listen for:** the kind of business, the country (EU means GDPR and the AI Act), the size, the principal, contractors and other outside parties.
**Tailors:** framework, Scope and Documents; the supervisory authority in "Not filed with any authority". A contractor or tool outside the EU/EEA that receives personal data brings in the transfer rules: write it down now and settle it in step 11.

## 2. Accountability

**Ask:** "Who is personally responsible for everything that leaves the business, including work an AI or a contractor did?"
**Listen for:** a named principal, the chain of accountability, whether a board or a compliance function exists.
**Tailors:** framework, Accountability and AI literacy. Confirm or adjust the seven roles; record who holds each in the business's own people list, and put the principal in the approval block. One person may hold every role in a small business; agents hold none.

## 3. AI Act classification

**Ask:** "Which of these is closest to how you use AI: (a) tools that help you produce work you review and deliver, (b) AI that makes recommendations or decisions that affect your clients or their users directly, (c) AI in a high-stakes area such as health, hiring, credit, law or safety?"
**Listen for:** each AI system or use, and the business's role in it: deployer (uses it under its own authority) or provider (builds one and puts it out under its own name).
**Tailors:** risk, AI Act classification: one row per use, with the role, the tier and why. Reviewed assistant and agent work is usually minimal risk plus the Article 50 duties. A high-risk use is written with its obligations and sent to legal review; it is never left as a footnote.

## 3.5 The agentic risk score

**No question.** Score each agent silently from steps 3 and 4 on the ten factors in the risk template (0, 0.5 or 1 each), then run `aivss-score` and show the sum, the band and the caveat.
**Signals toward High:** an agent that sends anything outside on its own, write access to production systems, no person before client-facing output, no way to trace why an action was taken, agents that coordinate with each other.
**Tailors:** risk, Agentic risk score: one row per agent. At Moderate or High the access and agents files get their extra sections (tool inventory, outbound data controls, a tested kill switch, memory scope, prompt injection defence).

## 4. Tools in use

**Ask:** "Which AI tools do you use today, and what does each one do?"
**Probe for:** the core models, agentic tools that act on their own, task tools, and what contractors use.
**Tailors:** tools, Permitted uses, Prohibited uses and Tools in use: one row per tool with vendor, use, type, highest data tier, account, owner and status. Personal or free accounts for the business's work are the usual gap.

## 5. Data handling

**Ask:** "What kinds of data pass through your AI tools? Client data, personal information, finances, code, credentials?"
**Probe for:** categories, special categories (health, biometrics), credentials, what contractors can reach.
**Tailors:** data, Records of processing and DPIA: one row per processing activity, and whether any needs a DPIA. The data quality section stays only if the business trains, fine-tunes or evaluates models, or builds data sets about people.

## 6. Classification

**Ask:** "How sensitive is what you handle? Any personal data, health information, financial records or credentials?"
**Tailors:** data, Classification, Shared and private, Never in a repo. Confirm or adjust the four tiers and what may go into AI tools at each. Credentials are Restricted and never go into any repo.

## 7. Authorization

**Ask:** "For each agent: what may it do on its own, and what needs a yes first?"
**Walk through when needed:** messages to clients, commits, deploys, financial documents, access, publishing, credentials.
**Tailors:** agents, Roster, Authorization levels and defaults, Agent to agent. Fill the roster; confirm or adjust each default per agent. Anything that leaves the business waits for a person; output several agents made together is reviewed before delivery; money, credentials and production deploys start only with a person. A loosening is a difference for the framework's table.

## 8. The review gate

**Ask:** "Walk me through what happens before something goes to a client. What do you see before you say yes?"
**Listen for:** where approvals are given, what the approver actually sees, whether a timer or an auto-advance pushes them.
**Tailors:** agents, The review gate and Overrides: where approvals are given and recorded, and where overrides are logged. A gate that shows "the AI recommends X, approve?" without the reasoning is a gap: record it as a deviation.

## 9. Accounts and integrations

**Ask:** "What does the AI connect to? APIs, databases, client systems, a CRM, other tools it reads from or writes to?"
**Probe for:** how many, whether they cross the business's boundary, whether an AI output triggers something irreversible.
**Tailors:** access, every section: the integrations table, the groups, the password manager by name, the cascade rules (more than three systems downstream of one output needs a circuit breaker; an output that creates a financial record waits for a person) and the kill switch.

## 10. Incidents

**Ask:** "If an agent makes a mistake that reaches a client, who handles it, and what are the first three things they do?"
**Tailors:** incidents: the contacts, the supervisory authority, the procedure per type (wrong content sent, personal data without a basis, wrong advice, a security incident, a recording without consent, an agent acting outside its authorization), the breach clock and the log. The principal must know the clock exists and where the authority is reached.

## 11. Vendors

**Ask:** "For each tool: do you know whether the vendor trains on your data, and where it keeps it?"
**Tailors:** tools, Vendor due diligence and Transfers: one row per vendor with data location, training, the processing agreement, the transfer basis, retention and actions. A vendor outside the EU/EEA needs a transfer basis, with a fallback where the basis is under challenge ([regulation.md](regulation.md#transfers)).

## 12. Disclosure and consent

**Ask:** "Do your clients know you use AI? How do you tell them?"
**Tailors:** transparency: the client text (offer the default if the agreements say nothing), what the business discloses beyond the law, consent for recordings, film and interviews (name the recording tools), and how objections are handled. Article 50's duties are not optional where they apply.

## 13. Skill governance

**Ask:** "How should your agents' skills be kept: anyone may add one, every one registered, or each approved before use?"
**Tailors:** agents, Skill governance. The default stance is *Managed*: every skill in use lies in a source folder in git, where the capability catalog lists it. Record how agents and capabilities are organized and who owns what, and why; three lines is enough for a small business.

## 14. The review schedule

**No question.** Propose the schedule from everything said: who checks what each working day, monthly, quarterly and yearly, and what triggers a review at once (a new tool or contractor, more autonomy for an agent, a breach or near miss, new processing, a change in the law, a new version of the default).
**Tailors:** framework, Review. Confirm or adjust who and how often.

## 15. Controls and verification

**No question.** For each control in the agents file (identity, review gate, authorization profile, audit trail, skill registry, kill switch), write how it is enforced in this business and one short test that shows it works. A control is *built* only when its test has passed; everything else stays *pending*. A policy without working controls is a paper document, not a practice.
**Tailors:** agents, Controls and verification.
