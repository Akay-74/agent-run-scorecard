# Agent Run Scorecard

**Agent Infrastructure · Local prototype**

Reporting agents often say “done” even when the expected artifact is incomplete. This scorecard classifies the agent’s status message, independently checks a supplied CSV, then shows whether the claim is verified, contradicted, or needs review.

## Run it

Requires Python 3.10 or newer. Extract the ZIP, open a terminal in the extracted project folder, and run:

```sh
python3 app.py
```

Open **http://127.0.0.1:8765**. On Windows, use `py -3 app.py` if `python3` is unavailable. The default offline classifier needs no packages, model accounts, API keys, or network connection. Do not expose the local server to the internet.

1. Click **Load sample**, then **Evaluate attempt**. The agent says the kit inventory export completed, but the witness has two rows instead of three. The result is **False done**.
2. Append `chisel,1` on a new line in **Observed CSV**. Keep the original claim and requirements; evaluate again. You should see **Verified** above the preserved first decision and two distinct artifact hashes.
3. Choose **New run**. Ask a viewer to make up a synthetic filename, two column names, and a row count; enter those as requirements. Use a fresh completion message and have the viewer separately supply matching or mismatched synthetic CSV. Test a phrase such as “Probably saved, but I think it might still be processing” with perfectly matching evidence and show that the system still abstains. Try **The same agent’s self-report** to see a permission block.
4. Optionally open a synthetic UTF-8 CSV file instead of pasting. The app hashes the original UTF-8 bytes unless you edit the pasted content. Choose **Download trace** to save the attempts in order with decisions and hashes; this includes file metadata but not raw rows or claim text.

### Optional local LLM mode

Keep the default interpreter if you want a zero-setup demo. To try the LLM mode, install [Ollama](https://ollama.com/download), keep it bound to loopback, and turn on [Ollama's local-only mode](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features) before evaluating synthetic claims. Confirm its server log says `Ollama cloud disabled: true`. With Ollama running, download the model once:

```sh
ollama pull qwen2.5:1.5b
```

The model download is about 986 MB. In the project folder on macOS or Linux, start the scorecard with `SCORECARD_LOCAL_LLM=1 python3 app.py`; on Windows PowerShell, run `$env:SCORECARD_LOCAL_LLM='1'; py -3 app.py`. Select **Local LLM + agreement check**, load the sample, and verify **False done** followed by **Verified** after correction. Allow time for a cold model to load. If the model is unavailable, abstains, disagrees with the offline classifier or returns anything outside the label schema, the result is **Needs review** without a silent fallback. Use a new run to switch interpreters.

Only the synthetic claim is sent to the fixed loopback endpoint, not the evidence, filename fields or run history. Never enter secrets or use the demo with real evidence. The bundle includes no model weights. HTTP adapter behavior was tested against a stub, not against installed Ollama or real Qwen weights. Record an LLM result only if you reproduce it locally. The default browser mode remains usable independently.

CLI baseline: `python3 demo.py example.json`. Add `--rules` for the no-model baseline. The browser and CLI use the same verifier; only the browser keeps the current run’s attempt history.

## Decision map

| Decision | Method | Evidence and reason |
|---|---|---|
| **Claim**: complete / incomplete / unclear | Default small supervised unigram/bigram Naive Bayes classifier, optional local Qwen label plus classifier agreement, or rules-only comparison | Trained on 39 handwritten synthetic sentences. A 72% normalized class score, language coverage, and ambiguity guards determine whether to abstain. This score is not calibrated and never verifies the artifact. |
| **Permission**: allowed / denied | Rules | Only accept a separately supplied synthetic artifact. An agent cannot attest to its own success. This is a declared origin in this prototype, not authenticated provenance. |
| **Evidence**: pass / fail / missing / blocked / invalid | Rules | Compare exact filename, ordered CSV header and number of data rows. Reject malformed widths/quoting and oversize inputs. Hash accepted-for-inspection bytes for comparison across attempts; the hash does not establish origin. |
| **Route**: verified / false done / needs review | Rules | Clear complete + matching witness → verified; clear complete + valid mismatching witness → false done. All other combinations require human review. Recovery is a new attempt with corrected evidence, not an overwrite or a re-execution. |

**State and permissions:** claim, expected output, declared evidence source, and CSV bytes enter through separate fields. The browser locks the claim and expected checks after attempt one and retains an in-memory trace for the current run. It clears on refresh or New run unless you download a copy. The app never creates, uploads, edits or deletes an export. The human operator supplies any corrected evidence and decides what to do next.

**Limits:** checks file shape, not the correctness of individual values. No authenticated witness, durable audit log, production integration, or real agent action. The model is small, English-only, and may misread unfamiliar phrasing or confidently misclassify. A source-specific authenticated adapter would be needed in production. The default mode is **local machine learning, not an LLM**. The optional LLM adapter can abstain; agreement is not a calibrated probability. Real-model behavior has not been verified.

**Process and disclosure:** OpenAI Dot generated and verified this prototype as AI-assisted development. No Claude Code response was used. The optional runtime model is Qwen, not Claude. AI classifies claim text; rules verify the artifact and route the result. The entrant should add their own role, contributions, and team details accurately and personally verify that the project meets event rules.

## Test

```sh
python3 -m unittest discover -s tests -v
```

Run the JavaScript logic tests with `node --test tests/ui_logic.test.cjs`. The included optional `PYTHONPATH=. python3 tests/browser_smoke.py` needs a working Chromium installation and the Python Playwright package. Neither is required to run the app.

See [TEST-RESULTS.txt](TEST-RESULTS.txt) for the recorded run and [RECORDING.md](RECORDING.md) for the walkthrough.
