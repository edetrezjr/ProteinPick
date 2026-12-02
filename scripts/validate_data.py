#!/usr/bin/env python3
"""Independently validate every prepared record against its provenance."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def decode(text):
    result = []
    i = 0
    escapes = {"t": "\t", "n": "\n", "r": "\r", "\\": "\\"}
    while i < len(text):
        if text[i] == "\\":
            i += 1
            if i == len(text) or text[i] not in escapes:
                raise ValueError("invalid prepared escape")
            result.append(escapes[text[i]])
        else:
            result.append(text[i])
        i += 1
    return "".join(result)


def validate(path):
    provenance = json.loads(path.with_suffix(".provenance.json").read_text())
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    if checksum != provenance["sha256"]:
        raise ValueError("checksum differs from provenance")
    codes = set()
    zero = 0
    with path.open(encoding="utf-8", newline="") as source:
        if source.readline().rstrip("\n") != "\t".join(provenance["fields"]):
            raise ValueError("unexpected prepared header")
        for line_number, line in enumerate(source, 2):
            fields = [decode(value) for value in line.rstrip("\n").split("\t")]
            if len(fields) != 5:
                raise ValueError(f"wrong column count at line {line_number}")
            code, name, brand, protein_text, calorie_text = fields
            protein, calories = float(protein_text), float(calorie_text)
            if not code.strip() or not name.strip() or not brand.strip() or code in codes:
                raise ValueError(f"missing text or duplicate ID at line {line_number}")
            if not (math.isfinite(protein) and math.isfinite(calories) and
                    0 <= protein <= 100 and 0 < calories <= 1000 and calories >= 3.5 * protein):
                raise ValueError(f"invalid nutrition at line {line_number}")
            codes.add(code)
            zero += protein == 0
    if len(codes) != provenance["stats"]["accepted_count"] or len(codes) < 100000:
        raise ValueError("record count does not meet provenance and 100,000-record requirement")
    stats = provenance["stats"]
    if stats["source_rows_inspected"] != len(codes) + stats["rejected_count"] + stats["duplicate_valid_code"]:
        raise ValueError("source row accounting does not balance")
    result = dict(status="PASS", accepted_count=len(codes), distinct_codes=len(codes),
                  zero_protein_count=zero, leading_zero_code_count=sum(code.startswith("0") for code in codes),
                  sha256=checksum)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=Path("data/foods.tsv"))
    try:
        validate(parser.parse_args().path)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Dataset validation FAILED: {error}\n")
