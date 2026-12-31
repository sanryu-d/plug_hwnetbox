"""Run pip-audit on the host's public Python package pins, outside the NetBox venv."""
import json
import subprocess
import sys

# Keep these findings visible. Only the exact reviewed host versions can warn.
# Revisit the reasoning in SECURITY.md on each update and before enabling OIDC.
REVIEWED = {
    ("pillow", "13.0.0", "CVE-2026-137940"),
    ("social-auth-core", "5.2.0", "CVE-2026-115910"),
}


def audit(requirements):
    result = subprocess.run(
        ["pip-audit", "--no-deps", "--disable-pip", "--progress-spinner", "off",
         "--format", "json", "-r", requirements], stdout=subprocess.PIPE, text=True)
    if result.returncode not in (0, 1) or not result.stdout:
        sys.exit("Audit did not complete.")
    report = json.loads(result.stdout)
    blocking = False
    found = 0
    for package in report["dependencies"]:
        name = package["name"].lower()
        if package.get("skip_reason"):
            print(f"Unverified dependency: {name} ({package['skip_reason']})")
            blocking = True
        for issue in package["vulns"]:
            found += 1
            ids = [issue["id"], *issue.get("aliases", [])]
            reviewed = any((name, package["version"], key) in REVIEWED for key in ids)
            blocking |= not reviewed
            level = "warning" if reviewed else "error"
            print(f"::{level}::{name} {package['version']} {', '.join(ids)}. Review SECURITY.md.")
    if blocking or (result.returncode and not found):
        sys.exit("Review new findings or incomplete dependency coverage.")


if __name__ == "__main__":
    audit(sys.argv[1])
