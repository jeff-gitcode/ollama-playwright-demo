# Verification and evidence

## Test record
| Field | Value |
|---|---|
| Date / time | {{RUN_TIMESTAMP}} |
| Commit SHA | {{COMMIT_SHA}} |
| Environment | {{ENVIRONMENT}} |
| Scenario | {{SCENARIO_ID}} |
| Tester | {{TESTER}} |
| Status | NOT RUN / PASS / FAIL / BLOCKED |

## Evidence checklist
- [ ] UI screenshot saved under `assets/screenshots/`
- [ ] API request and response captured (redacted)
- [ ] Relevant logs or traces captured (redacted)
- [ ] Automated test report linked, if applicable
- [ ] Expected result compared with actual result

## Results
| Step | Expected | Actual | Status | Evidence path |
|---|---|---|---|---|
| {{STEP}} | {{EXPECTED}} | NOT RUN | NOT RUN | {{PATH}} |

## Reproducibility
- Exact commands: {{COMMANDS}}
- Input fixture: {{FIXTURE_PATH}}
- Cleanup / reset: {{RESET_COMMAND}}

## Findings
- {{FINDING_OR_NONE}}

**Rule:** Never invent passing results or evidence. Record failures and limitations honestly.
