Feature: Ticker search API
  The ticker search experience is backed by an offline-first catalog.
  These scenarios pin the API contract that the typeahead and the results
  page depend on.

  Scenario: Typing a ticker prefix returns matching suggestions
    When I request ticker suggestions for "SB"
    Then the response status is 200
    And the suggestions include the ticker "SBIN"

  Scenario: Search is case-insensitive
    When I request ticker suggestions for "sbin"
    Then the response status is 200
    And the first suggestion is the ticker "SBIN"

  Scenario: No matches returns an empty list
    When I request ticker suggestions for "ZZZZZZ"
    Then the response status is 200
    And the suggestions are empty

  Scenario: Overlong query is rejected
    When I request ticker suggestions for a 51 character query
    Then the response status is 422

  Scenario: Sector filter narrows the ticker list
    When I list tickers filtered to the "Finance" sector
    Then every listed ticker belongs to "Finance"
