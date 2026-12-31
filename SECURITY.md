# Security review · 0.6.0

## Reporting

Send a private vulnerability report to the repository maintainer. Avoid exposing credentials, infrastructure identifiers, production data or proof-of-concept payloads in public issues.

## Dependency review on 2026-12-31

The native test installation uses NetBox 4.7.8. The [NetBox advisory GHSA-4mpm-p7ph-2g93](https://github.com/netbox-community/netbox/security/advisories/GHSA-4mpm-p7ph-2g93) lists the fix in 4.7.7. Two advisories remain in the pinned Python dependencies.

| Package | Finding | Applicability and follow-up |
| --- | --- | --- |
| Pillow 13.0.0 | [CVE-2026-137940](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) | The affected ImageMath operations are absent from this uploader. Only JPEG and PNG decoders are enabled. Recheck other image consumers and upgrade when a compatible fix is available. |
| social-auth-core 5.2.0 | [CVE-2026-115910](https://access.redhat.com/security/cve/cve-2026-115910) | The tested deployment uses local authentication. OIDC deployments require separate review. Check for a NetBox release supporting the upstream fix in 6.2.0 or a vendor backport before enabling OIDC. |

Neither finding has been patched by this plugin. The assessment covers this plugin and the tested configuration. It does not certify third-party plugins or other authentication deployments.

## Repeat for every update

- Check upstream [NetBox advisories](https://github.com/netbox-community/netbox/security/advisories), the pinned Docker image and the target installation. Inventory only public distributions before sending package names and versions to a vulnerability database.
- Generate a pinned requirements list from the target environment. Run `python3 dev/audit.py runtime.txt` with pip-audit in a separate environment. Review skipped dependencies and verify results against upstream bulletins.
- The CI check reports the two version-specific findings above as warnings. Any new finding, skipped package or incomplete scan must be investigated. Reassess both exceptions before each push. Never treat a green check as proof of absence of vulnerabilities.
- Verify authentication, model permissions, backup restoration and upload restrictions on the target version. Keep runtime secrets out of the repository. Do not independently replace NetBox's pinned dependencies on a live installation.
