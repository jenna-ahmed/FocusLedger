Feature: Study Groups and Weekly Group Challenges
  As a study-group member
  I want to collaborate with peers in weekly focus challenges
  So that we stay accountable and motivated together

  Scenario: Eligible completed sessions from members sum into the weekly group total
    Given a study group "Sprint Squad" with weekly goal 150 minutes
    And member "student-1" joined at "2026-11-30T08:00:00Z"
    And member "student-2" joined at "2026-11-30T09:00:00Z"
    When member "student-1" completes 2 focus sessions on "2026-12-01"
    And member "student-2" completes 1 focus sessions on "2026-12-02"
    Then the weekly group challenge total for week "2026-12-03" should be 75 minutes

  Scenario: Sessions before a member joins and interrupted sessions are excluded
    Given a study group "Algorithms Circle" with weekly goal 100 minutes
    And member "student-2" joined at "2026-12-02T12:00:00Z"
    When member "student-2" completes a session starting at "2026-12-01T10:00:00Z"
    And member "student-2" interrupts a session starting at "2026-12-02T14:00:00Z"
    And member "student-2" completes a session starting at "2026-12-02T15:00:00Z"
    Then the weekly group challenge total for week "2026-12-03" should be 25 minutes

  Scenario: Duplicate completion events are counted at most once
    Given a study group "Idempotent Crew" with weekly goal 100 minutes
    And member "student-1" joined at "2026-11-30T08:00:00Z"
    When member "student-1" submits duplicate completion for session "dup-01" on "2026-12-03"
    Then the weekly group challenge total for week "2026-12-03" should be 25 minutes
