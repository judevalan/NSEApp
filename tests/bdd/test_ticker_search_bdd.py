"""BDD pilot for the ticker search contract (capability: ticker-catalog).

Reference: openspec/specs/ticker-search-ui/spec.md (typeahead/filter backing)
Reference: openspec/specs/ticker-catalog/spec.md (search and list contract)
"""

import pytest
from pytest_bdd import scenarios, then, when

pytestmark = [pytest.mark.bdd, pytest.mark.spec("ticker-catalog")]

scenarios("features/ticker_search.feature")


@when("I request ticker suggestions for a 51 character query", target_fixture="response")
def _request_overlong(api_client):
    return api_client.get("/api/tickers/search", params={"q": "A" * 51})


@when('I request ticker suggestions for "SB"', target_fixture="response")
def _request_sb(api_client):
    return api_client.get("/api/tickers/search", params={"q": "SB"})


@when('I request ticker suggestions for "sbin"', target_fixture="response")
def _request_sbin_lower(api_client):
    return api_client.get("/api/tickers/search", params={"q": "sbin"})


@when('I request ticker suggestions for "ZZZZZZ"', target_fixture="response")
def _request_no_match(api_client):
    return api_client.get("/api/tickers/search", params={"q": "ZZZZZZ"})


@when('I list tickers filtered to the "Finance" sector', target_fixture="response")
def _list_finance(api_client):
    return api_client.get(
        "/api/tickers", params={"sector": "Finance", "page_size": 200}
    )


@then("the response status is 200")
def _status_ok(response):
    assert response.status_code == 200, response.text


@then("the response status is 422")
def _status_unprocessable(response):
    assert response.status_code == 422, response.text


@then('the suggestions include the ticker "SBIN"')
def _includes_sbin(response):
    tickers = [item["ticker"] for item in response.json()]
    assert "SBIN" in tickers


@then('the first suggestion is the ticker "SBIN"')
def _first_is_sbin(response):
    payload = response.json()
    assert payload, "expected at least one suggestion"
    assert payload[0]["ticker"] == "SBIN"


@then("the suggestions are empty")
def _suggestions_empty(response):
    assert response.json() == []


@then('every listed ticker belongs to "Finance"')
def _all_finance(response):
    payload = response.json()
    assert payload["items"], "expected a non-empty Finance page"
    assert {item["sector"] for item in payload["items"]} == {"Finance"}
