"""Check a pinned delegation record against a separate local criteria file."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from chasqui import contracts

DOCUMENT_LIMIT = 64 * 1024
CRITERION_ID = re.compile(r"[A-Za-z0-9_.-]{1,64}")


def _read_document(raw, fields, code, name):
    try:
        if len(raw) > DOCUMENT_LIMIT:
            raise ValueError("Document too large")
        body = contracts.json_object(raw)
        if (
            body.keys() != fields
            or body["schema_version"] != contracts.VERIFICATION_VERSION
        ):
            raise ValueError("Unexpected fields or schema version")
    except (TypeError, ValueError, RecursionError) as error:
        raise contracts.DelegationError(code, f"Invalid {name} document.") from error
    return body


def parse_criteria(raw):
    criteria = _read_document(
        raw,
        {"schema_version", "request", "model_digest", "findings"},
        "invalid_criteria",
        "criteria",
    )
    findings, model_digest = criteria["findings"], criteria["model_digest"]
    invalid = contracts.DelegationError(
        "invalid_criteria",
        "Specify a pinned model and distinct, nonempty expected findings.",
    )
    if (
        not isinstance(model_digest, str)
        or not contracts.SHA256_PATTERN.fullmatch(model_digest)
        or not isinstance(findings, dict)
        or not 1 <= len(findings) <= contracts.LIST_LIMIT
        or any(
            not CRITERION_ID.fullmatch(key)
            or not isinstance(value, str)
            or not value.strip()
            or len(value) > contracts.ITEM_LIMIT
            for key, value in findings.items()
        )
        or len(set(findings.values())) != len(findings)
    ):
        raise invalid
    try:
        contracts.validate_request(criteria["request"])
        for value in findings.values():
            value.encode("utf-8")
    except (contracts.DelegationError, UnicodeError) as error:
        raise invalid from error
    return criteria


def verify(raw_evidence, raw_criteria, expected_sha256):
    """Compare exact findings and identify the inputs needed to replay the check."""
    if len(raw_evidence) > DOCUMENT_LIMIT:
        raise contracts.DelegationError(
            "invalid_evidence", "The evidence document is too large."
        )
    evidence_digest = hashlib.sha256(raw_evidence).hexdigest()
    if evidence_digest != expected_sha256:
        raise contracts.DelegationError(
            "evidence_digest_mismatch",
            "The evidence bytes did not match the supplied SHA-256.",
        )
    evidence = _read_document(
        raw_evidence,
        {"schema_version", "request_sha256", "result"},
        "invalid_evidence",
        "evidence",
    )
    criteria = parse_criteria(raw_criteria)
    request_digest = contracts.request_sha256(criteria["request"])
    if evidence["request_sha256"] != request_digest:
        raise contracts.DelegationError(
            "request_mismatch",
            "The evidence is for a different task than the reviewer specified.",
        )
    result = contracts.validate_result(evidence["result"])
    observation = result["observation"]
    if observation["loaded_model_digest"] != criteria["model_digest"]:
        raise contracts.DelegationError(
            "model_identity_mismatch",
            "The recorded model did not match the reviewer’s pin.",
        )

    findings = result["proposal"]["findings"]
    expected = criteria["findings"]
    found = set(findings)
    checks = {
        key: "pass" if value in found else "fail" for key, value in expected.items()
    }
    unexpected = len(findings) - len(found.intersection(expected.values()))
    passed = unexpected == 0 and all(status == "pass" for status in checks.values())
    return {
        "schema_version": contracts.VERIFICATION_VERSION,
        "outcome": "pass" if passed else "fail",
        "checks": checks,
        "unexpected_finding_count": unexpected,
        "request_sha256": request_digest,
        "criteria_sha256": hashlib.sha256(raw_criteria).hexdigest(),
        "evidence_sha256": evidence_digest,
        "attempt_id": observation["attempt_id"],
        "model_digest": observation["loaded_model_digest"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--criteria",
        required=True,
        type=Path,
        help="Reviewer-owned JSON with schema_version, request, model_digest, and findings.",
    )
    parser.add_argument(
        "--evidence-sha256",
        required=True,
        help="Expected SHA-256 of the evidence on stdin.",
    )
    options = parser.parse_args()
    if not contracts.SHA256_PATTERN.fullmatch(options.evidence_sha256):
        parser.error("--evidence-sha256 must be 64 lowercase hexadecimal characters.")
    try:
        with options.criteria.open("rb") as stream:
            criteria = stream.read(DOCUMENT_LIMIT + 1)
        evidence = sys.stdin.buffer.read(DOCUMENT_LIMIT + 1)
        report = verify(evidence, criteria, options.evidence_sha256)
    except OSError:
        print(
            json.dumps(
                {"code": "unavailable", "message": "Could not read the review inputs."}
            )
        )
        return 2
    except contracts.DelegationError as error:
        print(json.dumps({"code": error.code, "message": str(error)}))
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0 if report["outcome"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
