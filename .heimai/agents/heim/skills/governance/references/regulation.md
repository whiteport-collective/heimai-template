---
name: regulation
source: heim
owner: idun
used_by: [idun]
skills: [governance]
version: 0.1.0
checked: 2026-11-19
review_by: 2026-12-01
---

# The law the policy rests on

Dated facts that change. **Checked 2026-11-19; to be reviewed by 2026-12-01**, when the next AI Act date passes. When `review_by:` has passed, the Watchdog warns; Idun drafts the update, its owner approves it, and it is released from HeimAI to every Heim like any release. Until then, say that a fact may be out of date before relying on it, and suggest legal review where a decision rests on it.

## GDPR

Applies to anyone processing personal data in the EU, and to anyone outside it who offers goods or services to, or monitors, people in the EU.

- **Art. 5:** the principles; Art. 5(2) makes the controller accountable for, and able to show, compliance.
- **Art. 22:** the right not to be subject to a decision based solely on automated processing with legal or similarly significant effects, with limited exceptions.
- **Art. 30:** records of processing, kept in writing and shown to the authority on request. The exemption for small organizations does not apply when processing is not occasional, and daily work with AI tools rarely is.
- **Art. 33:** a personal data breach is notified to the supervisory authority without undue delay and, where feasible, within 72 hours, unless it is unlikely to put people's rights at risk. Every breach is documented internally, notified or not (Art. 33(5)). A proposal in the general Digital Omnibus (COM(2025) 837) would make it 96 hours and only for high-risk breaches; it is proposed, not adopted.
- **Art. 35 and 36:** a DPIA before processing likely to result in high risk; prior consultation of the authority when high risk remains.
- **Art. 37(7):** a designated DPO's contact details are communicated to the authority.

### Transfers

Personal data sent outside the EU/EEA needs a basis under Chapter V: an adequacy decision (Art. 45) or appropriate safeguards such as standard contractual clauses (Art. 46). For US vendors, the EU–US Data Privacy Framework covers only certified organizations. The General Court upheld it on 3 September 2025 (T-553/23, Latombe); an appeal (C-703/25 P) is pending at the Court of Justice, so note a fallback such as standard contractual clauses.

## The EU AI Act

Regulation (EU) 2024/1689, as amended by the Digital Omnibus on AI, Regulation (EU) 2026/1744.

- **Art. 4:** AI literacy for the staff of every provider and deployer.
- **Art. 50:** transparency. People are told when they interact with an AI system such as a chatbot (50(1)); providers of generative AI mark output as AI-generated in a machine-readable way (50(2)); deployers tell people exposed to emotion recognition or biometric categorisation (50(3)) and disclose deepfakes (50(4)). AI-generated text published to inform the public on matters of public interest is disclosed, unless it has had human review or editorial control and someone holds editorial responsibility (50(4)).
- **High risk:** Annex III areas (biometrics, critical infrastructure, education, employment, essential private and public services such as benefits, credit scoring, life and health insurance pricing and emergency call triage, law enforcement, migration and border control, justice and democratic processes) and safety components of Annex I products. Providers: Arts. 8–15; deployers: Art. 26; a fundamental rights impact assessment (Art. 27) for public bodies, public services, credit scoring and life and health insurance pricing. An Annex III system that only performs a narrow procedural task is not high risk unless it profiles people (Art. 6(3)).
- **GPAI:** Arts. 53 and 55 apply to providers of general-purpose models; systemic risk is presumed above 10^25 FLOP of training compute (Art. 51). Using a model through a tool does not make a business a GPAI provider.
- **Free and open source:** largely exempt (Art. 2(12)), but not from Art. 50, and not when placed on the market as high risk.
- **What involves an authority under the Act:** registration in the EU database (Art. 49; for deployers, only public authorities), the results of a fundamental rights impact assessment (Art. 27(3)), serious incidents (Arts. 26(5) and 73).

### Dates (Art. 113, as amended)

| Date | What applies |
|---|---|
| 2 Feb 2025 | AI literacy (Art. 4) and the prohibited practices |
| 2 Aug 2025 | GPAI model obligations |
| 2 Aug 2026 | Art. 50 transparency and most remaining provisions |
| 2 Dec 2026 | Art. 50(2) marking for systems already on the market before 2 Aug 2026; new prohibitions on non-consensual intimate imagery and child sexual abuse material |
| 2 Dec 2027 | High risk, Annex III |
| 2 Aug 2028 | High risk, Annex I (regulated products) |

### Penalties

AI Act (Art. 99): up to €35M or 7% of global turnover for prohibited practices; up to €15M or 3% for most other obligations, deployer duties and Art. 50 included; up to €7.5M or 1% for misleading information to authorities; for SMEs, whichever is lower. GDPR (Art. 83): up to €20M or 4% (principles, legal basis, Art. 22, transfers); up to €10M or 2% (Arts. 30, 33, 35, 37).

## National authorities

Each country names its own. Example, Sweden: IMY is the GDPR supervisory authority. For the AI Act the government has given interim assignments, from 12 June 2026 until 31 December 2026 pending national legislation, to PTS (single point of contact), IMY, Finansinspektionen, Läkemedelsverket and Swedac. Check the business's own country at step 1.

## Voluntary benchmarks

- **NIST AI RMF 1.0** (NIST AI 100-1, January 2023; a revision is in progress): GOVERN, MAP, MEASURE, MANAGE. Often cited as reasonable care; not law.
- **ISO/IEC 42001:2023:** the management system standard for AI; the policy's roles, competence and review map to its clauses 5.3, 7.2, 7.3, 9.3 and 10.1.

## Sources the default cites

- Noah M. Kenney, *Governing Intelligence: Law, Privacy, Security, and Compliance in the Age of Artificial Intelligence* (Digital 520, 2026): the governance stack, the data quality targets and the override rate band, all recommendations, not law.
- OWASP AI Vulnerability Scoring System, AIVSS v0.8 (aivss.owasp.org): the ten amplification factors. Heim's bands on the factor sum are a heuristic of its own.
- Dan Shapiro, "The Five Levels: from Spicy Autocomplete to the Dark Factory" (January 2026): the adoption levels 0 to 5.
