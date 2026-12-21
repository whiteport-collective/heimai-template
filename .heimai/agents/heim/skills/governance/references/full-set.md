# The full set of twelve documents

The nine default files fit most businesses. A larger or high-risk one (more than ten people with outside stakeholders, a regulated area, a High agentic risk score, or a high-risk classification under the AI Act) may want the policy as twelve separate documents, the form auditors in some sectors expect. Propose it before `governance-init` runs, and confirm it; it is never a default.

The full set is built by splitting the nine tailored files, so nothing is lost and every rule keeps one home. `principles.md` stays a file of its own in both forms. Name the files `00-introduction.md` and so on in the business's folder, and list them in `policies.md`.

| Full set | From the default file and section |
|---|---|
| 00 Introduction | `framework` (all sections); controls and verification from `agents` |
| 02 AI use policy | `tools`: Permitted uses, Prohibited uses, Adding a tool, Tools in use |
| 03 Data processing register | `data` (all sections) |
| 04 AI risk assessment | `risk` (all sections) |
| 05 Incident response plan | `incidents` (all sections) |
| 06 Vendor assessment | `tools`: Vendor due diligence, Transfers outside the EU/EEA |
| 07 Human oversight protocol | `agents`: Authorization levels, The review gate, Overrides |
| 08 Client disclosure policy | `transparency` (all sections) |
| 09 Audit and review log | `framework`: Review, Version history; `principles`: Deviations now |
| 10 Access control groups policy | `access`: Accounts, Least privilege, Credentials, Access review |
| 11 System integration governance | `access`: Integrations, Kill switch; `risk`: the tool rows of the risk register |
| 12 Agent governance | `agents`: Roster, Authorization defaults, Agent to agent, Skill governance |

**What 11 and 12 add at Moderate or High risk:** the tool inventory with how each is authenticated, outbound data controls, the kill switch protocol and how tool integrations are vetted (11); per-agent authorization profiles, agent-to-agent rules, auditability and versioning, the pre-deployment risk classification, memory scope, and the defence against prompt injection (12).

**Splitting** is done by hand for now, with `governance-diff` afterwards to check that every rule of the nine files is found in the twelve (`governance-diff <twelve-folder> --old <nine-folder>` lists any rule that went missing as removed). A `governance-split` tool is not built; write it if a second business asks for the full set.
