"""Validate the exact commit being pushed, even if the working tree is dirty."""
import re
import subprocess
import sys


def git(*args):
    return subprocess.check_output(["git", *args], text=True)


def read(ref, path):
    return git("show", f"{ref}:{path}")


def version(text):
    return re.search(r'^\s*version\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"', text, re.M).group(1)


def check(base, head):
    release = version(read(head, "pyproject.toml"))
    if release != version(read(head, "netbox_hardware_stock/__init__.py")):
        sys.exit("Plugin and package versions differ.")
    for path in ["README.md", "CHANGELOG.md", "COMPATIBILITY.md", "SECURITY.md"]:
        if release not in read(head, path):
            sys.exit(f"Document {release} in {path}.")
    english, italian = read(head, "README.md").split("## Italiano", 1)
    if any("Codex" not in section or release not in section for section in (english, italian)):
        sys.exit("Update both README languages and preserve Codex attribution.")
    if base and base.strip("0"):
        paths = set(git("diff", "--name-only", base, head).splitlines())
        if paths and not {"README.md", "CHANGELOG.md"} <= paths:
            sys.exit("Every update must include README.md and CHANGELOG.md.")
        if any(p.startswith("netbox_hardware_stock/") or p == "pyproject.toml" for p in paths):
            before = version(read(base, "pyproject.toml"))
            if tuple(map(int, release.split("."))) <= tuple(map(int, before.split("."))):
                sys.exit("Increment the semantic version for plugin changes.")
    print(f"Documentation and version checks passed for {release}.")


if __name__ == "__main__":
    check(*sys.argv[1:])
