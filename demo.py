"""Print a report for a local synthetic case. No model service or network needed."""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

from claim_model import classify
from scorecard import Requirements, Witness, evaluate, read_claim


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--rules", action="store_true", help="use the rule-only baseline instead of the local model")
    args = parser.parse_args()
    data = json.loads(args.case.read_text(encoding="utf-8"))
    spec = Requirements(data["expected"]["filename"], tuple(data["expected"]["columns"]), data["expected"]["row_count"])
    witness = Witness(**data["witness"])
    assessment = (read_claim if args.rules else classify)(data["claim"])
    print(json.dumps(asdict(evaluate(spec, witness, assessment)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
