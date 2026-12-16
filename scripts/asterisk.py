"""Normalize a headerless Asterisk cdr_csv export, omitting phone numbers and raw channel IDs."""
import argparse
import csv
import re
from pathlib import Path


def convert(source, target):
    out = csv.writer(target)
    out.writerow(["call_id", "trunk", "duration", "billsec", "disposition"])
    for i, row in enumerate(csv.reader(source), 1):
        if len(row) < 16:
            raise ValueError(f"Row {i} is not the expected default cdr_csv layout.")
        duration,bill = int(row[12]), int(row[13])
        # Group by technology only. A user can remap an alias for per-trunk detail.
        tech = row[6].split("/")[0].upper()
        alias = tech if tech in {"PJSIP","SIP","IAX2","DAHDI","LOCAL"} else "OTHER"
        status = row[14].upper()
        if status not in {"ANSWERED","NO ANSWER","BUSY","FAILED","CONGESTION","CANCEL"}:
            status = "UNKNOWN"
        out.writerow([f"leg-{i}",alias,duration,bill,status])


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.input.open(encoding="utf-8-sig",newline="") as source, args.output.open("x",encoding="utf-8",newline="") as target:
        convert(source,target)
