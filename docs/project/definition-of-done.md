# Team Definition of Done (DoD)

A user story is considered **Done** only when every criterion below is satisfied:

1. **Implementation Complete:** All functional and non-functional requirements for the story are implemented cleanly in `src/` with no placeholder/fake buttons or `TODO` stubs.
2. **Acceptance Criteria Verified:** Every Given/When/Then acceptance criterion is satisfied and traceable to automated test evidence.
3. **TDD & BDD Coverage:** Core business rules are covered by unit tests in `tests/test_domain_rules.py`, live HTTP tests in `tests/test_api_integration.py`, and Gherkin scenarios in `features/*.feature`.
4. **Edge Cases Tested:** Midnight transitions, IANA time-zone boundaries, time-zone changes, interrupted sessions, and duplicate completion events are explicitly tested.
5. **Clean Build & CI Green:** All Python files compile cleanly, linter checks pass, and `.github/workflows/ci.yml` passes with zero failures.
6. **UI/UX Quality:** Responsive desktop/mobile layout, field-level validation messages, error/success toasts, and empty states are implemented and verified.
7. **Zero-Database Constraint:** No SQL, SQLite, or database dependency is introduced; persistence remains strictly atomic JSON file + Browser Local Storage.
8. **Documentation Updated:** `README.md`, `user-stories.md`, and `testing-report.md` reflect the delivered state.
