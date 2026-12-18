#!/usr/bin/env python3
"""Run the scanners that are installed, plus a built-in secret check.

Missing tools are recorded as skipped. This script does not invent findings.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "artifacts" / "security"
SKIP_PARTS = {".venv", "node_modules", ".git", "artifacts", ".expo", "dist", "build"}
SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bASIA[0-9A-Z]{16}\b"),
]


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def secret_scan() -> dict:
    findings = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_PARTS for part in path.parts):
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pyc"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                findings.append({"file": str(path.relative_to(ROOT)), "pattern": pattern.pattern})
                break
    return {"tool": "builtin-secret-scan", "status": "failed" if findings else "passed", "findings": findings}


def optional(command: list[str], name: str) -> dict:
    if shutil.which(command[0]) is None:
        return {"tool": name, "status": "skipped", "reason": f"{command[0]} is not installed"}
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    return {
        "tool": name,
        "status": "passed" if completed.returncode == 0 else "failed",
        "exit_code": completed.returncode,
        "stdout_tail": completed.stdout[-2000:],
        "stderr_tail": completed.stderr[-2000:],
    }


def main() -> None:
    tools = [
        secret_scan(),
        optional(["bandit", "-r", "services", "-q"], "bandit"),
        optional(["gitleaks", "detect", "--source", ".", "--no-git", "--redact"], "gitleaks"),
        optional(["trivy", "fs", "--severity", "HIGH,CRITICAL", "--exit-code", "1", "."], "trivy"),
    ]
    failed = [item["tool"] for item in tools if item["status"] == "failed"]
    report = {
        "generated_at": now(),
        "status": "failed" if failed else "passed",
        "summary": "Failed: " + ", ".join(failed) if failed else "No failed scanners. Skipped tools were not installed.",
        "tools": tools,
        "note": "Results reflect this workstation only. SonarQube and OWASP ZAP run in CI when those services are configured.",
    }
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report["summary"])
    print(f"Wrote {REPORT_DIR / 'report.json'}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
