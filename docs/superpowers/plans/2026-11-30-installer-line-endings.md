# Installer Line-Ending Integrity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make fresh checkouts pass source integrity validation with either Git `core.autocrlf` mode without weakening installer checks.

**Architecture:** Pin checkout text files to LF through `.gitattributes`, then generate hashes from those canonical bytes with the existing manifest generator. Add focused repository-contract tests and prove behavior through real fresh clones on Windows.

**Tech Stack:** Git attributes, Python 3.12 stdlib/unittest, PowerShell 5.1.

**Spec:** `docs/superpowers/specs/2026-11-30-installer-line-endings-design.md`

## Global Constraints

- Preserve skill and `opencode.json` contents.
- Do not bypass installer integrity checks or apply changes to global configuration.
- Generate `framework.json` only through `tests/write_framework_manifest.py`.
- All relevant Python and PowerShell tests must pass with zero skipped installer groups.

## Review Focus

- Windows `core.autocrlf=true`: fresh-clone test in Task 2 must produce LF sources and a passing preview.
- LF checkouts and non-Windows behavior: fresh-clone test with `false` in Task 2 must pass unchanged.
- Manifest/source drift: canonical-hash test in Task 1 and full manifest verification in Task 2 must fail on mismatch.
- Installer ownership safety: existing PowerShell sandbox suite in Task 2 must remain complete with zero skips.
- Repeated installation behavior: preview must remain read-only and report no required global changes for the already-current installation.

---

### Task 1: Canonical LF checkout contract

**Files:**
- Create: `.gitattributes`
- Modify: `framework.json`
- Test: `tests/test_repository_contract.py`

**Interfaces:**
- Consumes: existing `manifest["files"]` and `manifest["repository_metadata"]` mappings.
- Produces: LF-only text checkouts and canonical LF SHA-256 entries.

- [ ] **Step 1: Write failing repository-contract tests**
  Add `test_hashed_sources_have_lf_checkout_policy`, running real `git check-attr eol` for every manifest-listed source and asserting `eol: lf`. Add `test_manifest_hashes_canonical_lf_sources`, normalizing each listed source's CRLF bytes to LF before SHA-256 and asserting the recorded digest.
- [ ] **Step 2: Run the focused tests and confirm RED**
  Run `python -B -m unittest tests.test_repository_contract.RepositoryContractTests.test_hashed_sources_have_lf_checkout_policy tests.test_repository_contract.RepositoryContractTests.test_manifest_hashes_canonical_lf_sources -v`.
  Expected: missing `.gitattributes` failure and `opencode.json` digest mismatch.
- [ ] **Step 3: Implement the minimal fix**
  Create `.gitattributes` containing `* text=auto eol=lf`; run `python -B tests\write_framework_manifest.py` in the LF checkout and inspect the diff so only the stale metadata digest changes.
- [ ] **Step 4: Run focused tests and confirm GREEN**
  Repeat Step 2; expected two passing tests.

### Task 2: Full and real-checkout verification

**Files:**
- Verify only; no additional product files.

**Interfaces:**
- Consumes: Task 1 canonical checkout contract.
- Produces: evidence that source validation, installer behavior, and existing tests work.

- [ ] **Step 1: Run repository verification**
  Run all Python tests, `python -B tests\framework_support.py`, PowerShell installer tests, installer preview, self-scan, and `git diff --check`; require success and zero skipped installer groups.
- [ ] **Step 2: Verify actual fresh clones**
  Clone the fixed branch separately with `git -c core.autocrlf=true` and `git -c core.autocrlf=false`; in each run `framework_support.py` and the read-only PowerShell preview. Require identical source hashes and no integrity mismatch.
- [ ] **Step 3: Review the final diff**
  Confirm only `.gitattributes`, `framework.json`, focused tests, and the approved design/plan documents changed. Leave the user's original working checkout and global installation untouched.
