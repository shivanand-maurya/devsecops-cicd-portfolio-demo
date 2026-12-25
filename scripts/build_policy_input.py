#!/usr/bin/env python3
"""Combine Trivy JSON and an SPDX SBOM into one OPA input document."""

import argparse
import json
from pathlib import Path


def read_json(path):
    with Path(path).open(encoding="utf-8") as source:
        return json.load(source)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trivy", required=True, help="Trivy image scan JSON")
    parser.add_argument("--sbom", required=True, help="SPDX JSON SBOM")
    parser.add_argument("--output", required=True, help="Output OPA input JSON")
    args = parser.parse_args()

    evidence = {"trivy": read_json(args.trivy), "sbom": read_json(args.sbom)}
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
