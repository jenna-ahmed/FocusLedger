Feature: Pomodoro Sessions, Daily Focus Log, and Goal-Based Streaks
  As a university student
  I want to run course-linked 25-minute Pomodoro sessions and track my streak
  So that only real uninterrupted study counts toward my daily goal

  Scenario: Completing two uninterrupted sessions meets the daily goal and advances the streak
    Given a student with daily goal 2 sessions in timezone "Africa/Cairo"
    And the student has a course "SET 312" named "Agile Software Engineering"
    When the student completes 2 uninterrupted focus sessions on "2026-12-03" for "SET 312"
    Then the daily focus total on "2026-12-03" for "SET 312" should be 50 minutes
    And the current streak evaluated on "2026-12-03" should be 1 day

  Scenario: Interrupted sessions contribute zero minutes and never advance the streak
    Given a student with daily goal 2 sessions in timezone "Africa/Cairo"
    And the student has a course "CS 301" named "Algorithms"
    When the student completes 1 uninterrupted focus sessions on "2026-12-03" for "CS 301"
    And the student interrupts 2 focus sessions on "2026-12-03" for "CS 301"
    Then the daily focus total on "2026-12-03" for "CS 301" should be 25 minutes
    And the current streak evaluated on "2026-12-03" should be 0 days

  Scenario: Missing a full local calendar day resets the current streak to zero
    Given a student with daily goal 2 sessions in timezone "Africa/Cairo"
    And the student has a course "SET 312" named "Agile Software Engineering"
    When the student completes 2 uninterrupted focus sessions on "2026-12-01" for "SET 312"
    Then the current streak evaluated on "2026-12-03" should be 0 days

  Scenario: Ongoing day does not prematurely reset an existing streak from yesterday
    Given a student with daily goal 2 sessions in timezone "Africa/Cairo"
    And the student has a course "SET 312" named "Agile Software Engineering"
    When the student completes 2 uninterrupted focus sessions on "2026-12-01" for "SET 312"
    And the student completes 2 uninterrupted focus sessions on "2026-12-02" for "SET 312"
    And the student completes 1 uninterrupted focus sessions on "2026-12-03" for "SET 312"
    Then the current streak evaluated on "2026-12-03" should be 2 days

  Scenario: Midnight-crossing session is credited to the local start date
    Given a student with daily goal 1 sessions in timezone "Africa/Cairo"
    And the student has a course "CS 308" named "Computer Networks"
    When the student completes a session starting at "2026-12-03T21:50:00Z" for "CS 308"
    Then the daily focus total on "2026-12-03" for "CS 308" should be 25 minutes
