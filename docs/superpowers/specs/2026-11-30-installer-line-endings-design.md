# Installer line-ending integrity fix

## Intent

Make fresh repository checkouts pass the installer payload and metadata integrity checks regardless of the user's Git `core.autocrlf` setting. The current release mixes LF hashes with one CRLF hash and has no checkout line-ending policy.

## Goals and constraints

- Preserve the contents of the audit skill, `opencode.json`, and the managed global configuration.
- Make hashed source files deterministic across supported checkouts.
- Regenerate `framework.json` with the repository's existing deterministic generator.
- Verify fresh clones with `core.autocrlf=true` and `core.autocrlf=false` before applying any global installation change.
- Do not weaken or bypass installer integrity checks.

## Approaches

1. **Repository LF policy plus regenerated manifest (selected):** add `.gitattributes` with `* text=auto eol=lf`, regenerate the manifest, and test both checkout modes. This fixes both observed root causes.
2. **Manifest-only hash edit:** rejected because a default Windows checkout would still rewrite the payload and fail integrity checks.
3. **Normalize files inside the installer:** rejected because it would change verified source bytes and weaken the integrity contract.

## Implementation and verification

Add the LF policy and regenerate `framework.json` using `tests/write_framework_manifest.py`. Add a focused regression check that the manifest hashes canonical LF Git content rather than platform-specific checkout bytes where practical. Run the manifest check, Python tests, PowerShell installer tests, installer preview, and fresh-clone checks under both `core.autocrlf` modes. No global `-Apply` is needed unless the validated installer reports a real managed payload difference.
