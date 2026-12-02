#!/usr/bin/env python3
"""Stream OFF's UTF-8 TSV export into ProteinPick's escaped, five-column TSV."""
import argparse
from collections import Counter
from contextlib import ExitStack
from datetime import datetime, timezone
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys
import urllib.request
from zoneinfo import ZoneInfo

SOURCE_URL = "https://static.openfoodfacts.org/data/en.openfoodfacts.org.products.csv.gz"
FIELDS = ["code", "product_name", "brands", "proteins_100g", "energy-kcal_100g"]
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z")


def escape(value):
    return value.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")


def clean_row(row):
    """Return a normalized record and its first rejection reason, if any."""
    code, name, brand = (row.get(k, "").strip() for k in FIELDS[:3])
    if not code or not name:
        return None, "missing_id_or_name"
    values = [row.get(k, "").strip() for k in FIELDS[3:]]
    if any(not v for v in values):
        return None, "missing_nutrition"
    if any(not NUMBER.fullmatch(v) for v in values):
        return None, "invalid_number"
    protein, calories = map(float, values)
    if not math.isfinite(protein) or not math.isfinite(calories):
        return None, "nonfinite_number"
    if protein < 0 or calories <= 0:
        return None, "negative_protein_or_nonpositive_calories"
    # Conservative screening, not a guarantee of label accuracy. The 3.5 kcal/g
    # lower bound tolerates some rounding around protein's usual 4 kcal/g.
    if protein > 100 or calories > 1000 or calories < 3.5 * protein:
        return None, "implausible_nutrition"
    return [code, name, brand or "Unknown brand", repr(protein), repr(calories)], None


def prepare(source, output, limit, metadata):
    csv.field_size_limit(64 * 1024 * 1024)
    reader = csv.reader(source, delimiter="\t", quotechar='"', strict=True)
    header = next(reader, None)
    if not header or len(header) != len(set(header)) or not set(FIELDS).issubset(header):
        raise ValueError("Expected a UTF-8 tab-separated OFF export with fields: " + ", ".join(FIELDS))
    positions = [header.index(k) for k in FIELDS]
    counts = Counter()
    seen = set()
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as target:
            target.write("\t".join(FIELDS) + "\n")
            for values in reader:
                counts["source_rows_inspected"] += 1
                if len(values) != len(header):
                    counts["malformed_columns"] += 1
                    continue
                row = dict(zip(FIELDS, (values[i] for i in positions)))
                record, reason = clean_row(row)
                if reason:
                    counts[reason] += 1
                    continue
                if record[0] in seen:
                    counts["duplicate_valid_code"] += 1
                    continue
                seen.add(record[0])
                target.write("\t".join(map(escape, record)) + "\n")
                if len(seen) == limit:
                    break
        if len(seen) < limit:
            raise ValueError(f"Only {len(seen)} valid distinct records; requested {limit}. Output not replaced.")
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    rejection_names = ["missing_id_or_name", "missing_nutrition", "invalid_number", "nonfinite_number",
                       "negative_protein_or_nonpositive_calories", "implausible_nutrition", "malformed_columns"]
    stats = {k: counts[k] for k in ["source_rows_inspected"] + rejection_names + ["duplicate_valid_code"]}
    stats.update(accepted_count=len(seen), rejected_count=sum(counts[k] for k in rejection_names),
                 kj_fallback_count=0)
    metadata.update(stats=stats, source_url=SOURCE_URL, fields=FIELDS,
                    selection=f"First {limit} valid distinct product codes in export order; not a random sample",
                    encoding="UTF-8", source_delimiter="tab; CSV quoting", prepared_format="escaped-tsv-v1",
                    reference_basis="Both nutrition values per 100 g OR 100 ml as recorded by OFF; individual basis unspecified",
                    cleaning="Strip outer whitespace; require ID/name/nutrition; finite decimal numbers; 0<=protein<=100; 0<kcal<=1000; kcal>=3.5*protein; keep zero protein; first valid occurrence per code; missing brand becomes Unknown brand; no kJ fallback",
                    sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                    prepared_bytes=output.stat().st_size,
                    prepared_at_utc=datetime.now(timezone.utc).isoformat())
    output.with_suffix(".provenance.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--input", type=Path, help="Local .gz archive or uncompressed OFF TSV")
    group.add_argument("--download", action="store_true", help="Stream directly from OFF; stop at requested count")
    parser.add_argument("--output", type=Path, default=Path("data/foods.tsv"))
    parser.add_argument("--limit", type=int, default=100000)
    parser.add_argument("--retrieved-on", help="Actual local archive retrieval date, YYYY-MM-DD")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    if args.retrieved_on:
        try:
            datetime.strptime(args.retrieved_on, "%Y-%m-%d")
        except ValueError:
            parser.error("--retrieved-on must be YYYY-MM-DD")
    metadata = {}
    try:
        with ExitStack() as stack:
            if args.download:
                request = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "ProteinPick-COP3530/1.0 (educational dataset preparation)"})
                response = stack.enter_context(urllib.request.urlopen(request, timeout=120))
                metadata.update(retrieved_on=datetime.now(ZoneInfo("America/New_York")).date().isoformat(),
                                retrieval_timezone="America/New_York", resolved_url=response.url,
                                source_last_modified=response.headers.get("Last-Modified"),
                                source_etag=response.headers.get("ETag"))
                raw = stack.enter_context(gzip.GzipFile(fileobj=response))
            else:
                metadata.update(retrieved_on=args.retrieved_on or "UNKNOWN: supply --retrieved-on for provenance", input_filename=args.input.name)
                raw = stack.enter_context(gzip.open(args.input, "rb") if args.input.suffix == ".gz" else args.input.open("rb"))
            source = stack.enter_context(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
            result = prepare(source, args.output, args.limit, metadata)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (OSError, ValueError, csv.Error, UnicodeError) as error:
        parser.exit(1, f"Preparation failed: {error}\nCheck the archive, network, UTF-8 encoding, and OFF field header.\n")


if __name__ == "__main__":
    main()
