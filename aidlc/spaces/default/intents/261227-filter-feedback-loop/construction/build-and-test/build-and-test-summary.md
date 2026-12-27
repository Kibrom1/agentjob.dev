# Build and Test Summary

## Status

The build and every test pass. Nothing was committed, pushed, deployed or applied to a live service.

This stage filled the gaps listed under "Not run" in `../code-generation/code-summary.md`: the browser test passed in Chromium, `eval_reader` logged in with a password, and the pull request check was rehearsed locally. The type check now passes too, after `npm ci`.

## Test types

- Unit tests: Python and web
- Database tests: SQL files and the ingestion contract test
- Browser test: the project's existing scenario, with the reject step updated
- No extra test instructions were written, because this work uses the Minimal test strategy

## Coverage expectations

No line-coverage floor applies. Each requirement needs code or a test behind it, and all 25 have one.

## Target Verification Matrix

| Target ID | Source | Expected | Actual | Evidence | Owning Stage | Verdict |
|---|---|---|---|---|---|---|
| NFR4 | `requirements.md` | Pull request check finishes in under 5 minutes | 10 s in a local rehearsal, with a 5-minute stop in the workflow | `test-results.md` | build-and-test | Met |
| TC-1 | Testing Contract | Existing suite stays green | 0 failures | `test-results.md` | build-and-test | Met |
| TC-2 | Testing Contract | One test per requirement | 25 of 25 covered | `cross-unit-traceability.md` | build-and-test | Met |
| FR3.3 | `requirements.md` | Precision and recall not below the base branch | Both higher | `test-results.md` | build-and-test | Met |
| TC-3 | Testing Contract | Tests run in CI before merge | N/A | The plan runs no CI Pipeline; the project's existing CI covers it | N/A | N/A |

## Readiness

- **Build-ready:** yes
- **Test-ready:** yes
- **Deployment-ready:** the code is. The owner's one-time steps in `ingestion/eval/README.md` come with the release.

## Known limitations

- The pull request check has not run on GitHub, and the encrypted connection through Supabase's pooler is untested. The first real pull request will show both.
- The filter scores are optimistic: Claude wrote the labels and the rules, and scored the rules on the same postings.
- Until the new app is deployed, the old Reject button fails once the migrations are applied.
- `eval import` must run before the first `eval collect`.
