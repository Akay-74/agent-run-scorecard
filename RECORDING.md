# Recording and submission

The entrant records and submits. Nothing has been published, deployed or submitted for you.

- Explain your own contribution, the reporting problem, and why an agent status message does not count as evidence. Name the interpreter actually used. For the default demo it is local Naive Bayes plus evidence rules, not an LLM.
- Show **Load sample → Evaluate attempt → False done**. Expand on the row mismatch and the four typed decisions. Save the corrected synthetic CSV as `kits.csv`, open it with the file picker, re-evaluate, and show **Verified** without erasing the failed attempt. Download the trace JSON so the decisions and both hashes can accompany the test evidence.
- Start a new run and ask someone watching to invent input that is not the sample. Make up a filename, columns and expected row count. Supply a separate artifact; then show either a confidence abstention, self-report denial, or alternate mismatch.
- Show the tests and name at least three failure cases: missing evidence, rejected self-report, malformed CSV, or contradictory status text. Explain that source authenticity is simulated and the tool does not perform the export.
- Give judges an accessible source or repository link and a recorded workflow, plus the decision map and testing evidence. A private ChatGPT ZIP alone is not a judge-accessible link. Deployment is optional per the event overview.
- Open the video and source links signed out and verify them in the event preview. Submit on [StudentChakra](https://www.studentchakra.com/hackathons/2) and verify its receipt or organizer confirmation. A Devpost submission badge does not confirm receipt on StudentChakra.
- Deadline: **December 1, 2026, 2:00 PM IST**. See [official schedule](https://accountable-agents.devpost.com/details/dates), [requirements](https://accountable-agents.devpost.com/#requirements), and [rules](https://accountable-agents.devpost.com/rules). No event-specific video length was verified.

The rubric asks for appropriate LLM use where language understanding is required. This bundle has a tested default classifier and a stub-tested optional LLM adapter. Claim live LLM use only if you personally run and verify it. In either mode, do not claim that the system authenticates the witness or checks that individual CSV values are correct.
