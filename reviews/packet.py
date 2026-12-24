"""Create an assigned review sheet or check a return. Never modifies approvals."""
import argparse
import csv
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
GATES = dict(P="power", R="rf", Z="impedance", B="parts",
             M="mechanical", I="independent")
KEYS = ["id", "gate", "check", "candidate_commit", "scope_sha256"]
FIELDS = KEYS + ["reviewer", "date", "status", "evidence", "reason", "action", "recheck"]


def assignment(commit, ids):
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("Supply the full lowercase candidate commit")
    ledger = subprocess.check_output(
        ["git", "show", commit + ":hardware/preorder-reviews.json"], cwd=HERE)
    gates = [item["id"] for item in json.loads(ledger)["reviews"]]
    if sorted(gates) != sorted(GATES.values()):
        raise ValueError("Review categories disagree with the candidate ledger")
    scope = (HERE / "SCOPE.md").read_bytes()
    digest = hashlib.sha256(scope).hexdigest()
    tasks = re.findall(r"^### ([A-Z][0-9]{2}) · (.+)$", scope.decode(), re.M)
    if {key[0] for key, _ in tasks} != set(GATES) or len(dict(tasks)) != len(tasks):
        raise ValueError("Missing, unexpected or duplicate scope IDs")
    if ids and (len(set(ids)) != len(ids) or set(ids) - dict(tasks).keys()):
        raise ValueError("Unknown or duplicate assignment ID")
    return {key: dict(zip(KEYS, [key, GATES[key[0]], name, commit, digest]))
            for key, name in tasks if not ids or key in ids}


def check(stream, expected):
    reader = csv.DictReader(stream, strict=True)
    if reader.fieldnames != FIELDS:
        raise ValueError("Use the supplied CSV header and column order")
    seen, problems, attention = set(), [], []
    for number, row in enumerate(reader, 2):
        key = row["id"]
        if key not in expected or key in seen:
            problems.append(f"row {number}: unexpected or duplicated ID {key!r}")
            continue
        seen.add(key)
        if None in row or None in row.values():
            problems.append(f"{key}: wrong number of columns")
            continue
        for field, value in expected[key].items():
            if row[field] != value:
                problems.append(f"{key}: changed {field}")
        for field in FIELDS[len(KEYS):]:
            if not row[field].strip() or row[field].strip().lower() in {"pending", "tbd", "todo"}:
                problems.append(f"{key}: missing {field}")
        try:
            if date.fromisoformat(row["date"]).isoformat() != row["date"]:
                raise ValueError
        except ValueError:
            problems.append(f"{key}: expected date YYYY-MM-DD")
        if row["status"] not in {"PASS", "FIX", "OPEN", "NA"}:
            problems.append(f"{key}: invalid status")
        elif row["status"] != "PASS":
            attention.append(key + "=" + row["status"])
    problems.extend(f"{key}: missing row" for key in expected if key not in seen)
    if problems:
        raise ValueError("\n".join(problems))
    return attention


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True, help="frozen design commit, 40 hex digits")
    parser.add_argument("--ids", nargs="+", help="assigned IDs, space separated, default all")
    parser.add_argument("--check", type=Path, help="read a returned CSV instead of creating one")
    args = parser.parse_args()
    try:
        expected = assignment(args.commit, args.ids)
        if not args.check:
            writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(expected.values())
            return 0
        with args.check.open(encoding="utf-8-sig", newline="") as stream:
            attention = check(stream, expected)
    except (ValueError, OSError, csv.Error, subprocess.CalledProcessError) as exc:
        print(f"Invalid packet: {exc}", file=sys.stderr)
        return 1
    print(f"{len(expected)} assigned rows accounted for. Format only. Evidence unverified.")
    if attention:
        print("Human disposition needed:", ", ".join(attention))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
