Feature: News context
  News articles are fetched, stored, and queried per ticker. These scenarios
  cover the repository contract in openspec/specs/news-context/spec.md.

  Scenario: Articles are returned newest first
    Given a repository with SBIN articles published 2 hours and 2 days ago
    When I query SBIN news with limit 10 and days 7
    Then I receive 2 articles
    And the articles are ordered newest first

  Scenario: The limit keeps the most recent articles
    Given a repository with 15 SBIN articles, one per hour
    When I query SBIN news with limit 5 and days 7
    Then I receive 5 articles
    And the first article is the most recent one

  Scenario: The time window excludes older articles
    Given a repository with SBIN articles published 2 days and 10 days ago
    When I query SBIN news with limit 10 and days 7
    Then I receive 1 article
    And the article headline is "Recent Article"

  Scenario: A ticker with no news returns an empty list
    Given an empty news repository
    When I query TCS news with limit 10 and days 7
    Then I receive no articles

  Scenario: A saved article is retrievable by ticker and URL
    Given an empty news repository
    When I save an SBIN article with URL "https://example.com/sbin-expansion"
    Then the article is retrievable by ticker
    And the article is retrievable by URL

  Scenario: A future publication date is rejected
    Given an empty news repository
    When I save an SBIN article published tomorrow
    Then the save is rejected as an invalid publication date

  Scenario: An overlong headline is rejected
    Given an empty news repository
    When I save an SBIN article with a 501 character headline
    Then the save is rejected as an invalid headline
