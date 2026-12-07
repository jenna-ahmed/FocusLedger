Feature: Smart Planning, Reminders, and Gamification
  As a student
  I want task reminders and fair XP rewards
  So that I meet deadlines and feel rewarded only for genuine focus

  Scenario: Interrupted sessions award zero XP while completed sessions unlock badges
    Given a student with daily goal 1 sessions in timezone "Africa/Cairo"
    And the student has a course "SET 312" named "Agile Software Engineering"
    When the student interrupts 2 focus sessions on "2026-12-03" for "SET 312"
    Then the student total XP should be 0
    When the student completes 1 uninterrupted focus sessions on "2026-12-03" for "SET 312"
    Then the student total XP should be 250

  Scenario: Task reminder triggers once and never triggers for completed tasks
    Given a pending task "Submit Lab 6" due at "2026-12-03T13:00:00Z" with 60 minute reminder
    And a completed task "Submit Lab 5" due at "2026-12-03T13:00:00Z" with 60 minute reminder
    Then evaluating reminders at "2026-12-03T12:15:00Z" should produce 1 reminder
