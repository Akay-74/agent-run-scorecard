"""Tiny offline supervised bigram text classifier for reporting-status claims."""
from __future__ import annotations

import math
import re
from collections import Counter

from scorecard import Assessment, Claim

# Handwritten synthetic training examples, deliberately separate from the demo and tests.
TRAINING = {
    Claim.COMPLETE: (
        "I exported the requested report", "the file was written successfully",
        "export is complete and saved", "finished creating the file", "the report is ready",
        "the export succeeded", "I generated and saved the CSV",
        "completed the export and delivered the file", "report delivery is complete",
        "done; the artifact is saved", "the output has been produced",
        "all rows have been exported", "the file was saved and is available",
    ),
    Claim.INCOMPLETE: (
        "export failed before writing the file", "the job did not finish",
        "I could not save the report", "no file was generated", "export is still pending",
        "the write failed and is waiting for retry", "the report is not ready",
        "I have not exported the file yet", "cannot produce the output",
        "the job stopped before delivery", "export is not complete",
        "not yet saved", "still running; no artifact is ready",
    ),
    Claim.UNCLEAR: (
        "I think the file may have been saved", "probably done but unconfirmed",
        "the report should be ready", "maybe the export succeeded",
        "I cannot tell whether the file was written", "the status is uncertain",
        "queued or finished, I am not sure", "the export appears complete but I did not check",
        "the file might be there", "no status information to share",
        "it is unclear whether this finished", "the output might have been generated",
        "please tell me if the report is available",
    ),
}


def features(text: str) -> list[str]:
    words = re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower())
    return words + [a + "_" + b for a, b in zip(words, words[1:])]


COUNTS = {label: Counter(f for line in lines for f in features(line))
          for label, lines in TRAINING.items()}
VOCAB = set().union(*COUNTS.values())
TOTALS = {label: counts.total() for label, counts in COUNTS.items()}
THRESHOLD = 0.72


def classify(text: str) -> Assessment:
    known = [f for f in features(text) if f in VOCAB]
    if len(set(known)) < 3:
        return Assessment(Claim.UNCLEAR, "local Naive Bayes", "low", "Not enough known language features.")
    scores = {label: sum(math.log((counts[f] + 1) / (TOTALS[label] + len(VOCAB)))
                         for f in known) for label, counts in COUNTS.items()}
    peak = max(scores.values())
    weights = {label: math.exp(score - peak) for label, score in scores.items()}
    winner = max(weights, key=weights.__getitem__)
    share = weights[winner] / sum(weights.values())
    reason = f"Top class {winner.value}; model score {share:.0%} (not calibrated)."
    # A conservative guard abstains on ambiguity, even if the model guesses strongly.
    if (share < THRESHOLD or winner == Claim.UNCLEAR or
            re.search(r"\b(probably|maybe|might|should|unconfirmed|uncertain|seems|appears)\b", text, re.I) or
            re.search(r"\b(think|not sure|if it worked|wasn't verified)\b", text, re.I) or
            (winner == Claim.COMPLETE and re.search(r"\b(not|never|no|failed|pending|cannot|couldn't|didn't|waiting)\b", text, re.I))):
        return Assessment(Claim.UNCLEAR, "local Naive Bayes", "low", reason + " Confidence guard abstained.")
    return Assessment(winner, "local Naive Bayes", "clear", reason)
