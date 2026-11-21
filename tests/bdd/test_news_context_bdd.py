"""BDD pilot for the news repository contract (capability: news-context).

Reference: openspec/specs/news-context/spec.md
Reference: openspec/specs/news-context/bdd-scenarios.md
"""

from datetime import UTC, datetime, timedelta

import pytest
from pytest_bdd import given, scenarios, then, when

from src.news_context.domain import NewsArticle, Sentiment
from src.news_context.domain.news_article import (
    InvalidHeadlineError,
    InvalidPublishedAtError,
)
from src.stock_context.domain.ticker import Ticker

pytestmark = [pytest.mark.bdd, pytest.mark.spec("news-context")]

scenarios("features/news_context.feature")


def _article(ticker: str, headline: str, published_at: datetime, url=None):
    return NewsArticle(
        ticker=Ticker(ticker),
        headline=headline,
        summary=f"Summary for {headline}",
        source="Test Source",
        published_at=published_at,
        sentiment=Sentiment.NEUTRAL,
        url=url,
    )


@given("an empty news repository")
def _empty_repository(news_state):
    news_state["repository"].clear()


@given(
    "a repository with SBIN articles published 2 hours and 2 days ago",
    target_fixture="news_state",
)
def _two_articles():
    from src.news_context.infrastructure import FakeNewsRepository

    repository = FakeNewsRepository()
    now = datetime.now(UTC)
    repository.save(_article("SBIN", "Recent Article", now - timedelta(hours=2)))
    repository.save(_article("SBIN", "Older Article", now - timedelta(days=2)))
    return {"repository": repository, "query": [], "saved": None, "error": None}


@given(
    "a repository with 15 SBIN articles, one per hour",
    target_fixture="news_state",
)
def _fifteen_articles():
    from src.news_context.infrastructure import FakeNewsRepository

    repository = FakeNewsRepository()
    now = datetime.now(UTC)
    for index in range(15):
        repository.save(
            _article("SBIN", f"Article {index}", now - timedelta(hours=index))
        )
    return {"repository": repository, "query": [], "saved": None, "error": None}


@given(
    "a repository with SBIN articles published 2 days and 10 days ago",
    target_fixture="news_state",
)
def _recent_and_old():
    from src.news_context.infrastructure import FakeNewsRepository

    repository = FakeNewsRepository()
    now = datetime.now(UTC)
    repository.save(_article("SBIN", "Recent Article", now - timedelta(days=2)))
    repository.save(_article("SBIN", "Old Article", now - timedelta(days=10)))
    return {"repository": repository, "query": [], "saved": None, "error": None}


@when("I query SBIN news with limit 10 and days 7")
def _query_sbin(news_state):
    news_state["query"] = news_state["repository"].find_by_ticker(
        Ticker("SBIN"), limit=10, days=7
    )


@when("I query SBIN news with limit 5 and days 7")
def _query_sbin_limited(news_state):
    news_state["query"] = news_state["repository"].find_by_ticker(
        Ticker("SBIN"), limit=5, days=7
    )


@when("I query TCS news with limit 10 and days 7")
def _query_tcs(news_state):
    news_state["query"] = news_state["repository"].find_by_ticker(
        Ticker("TCS"), limit=10, days=7
    )


@when('I save an SBIN article with URL "https://example.com/sbin-expansion"')
def _save_with_url(news_state):
    article = _article(
        "SBIN",
        "SBI Announces Major Expansion Plan",
        datetime.now(UTC) - timedelta(hours=1),
        url="https://example.com/sbin-expansion",
    )
    news_state["repository"].save(article)
    news_state["saved"] = article


@when("I save an SBIN article published tomorrow")
def _save_future(news_state):
    try:
        news_state["repository"].save(
            _article("SBIN", "Tomorrow", datetime.now(UTC) + timedelta(days=1))
        )
    except Exception as error:  # noqa: BLE001 - captured for the assertion
        news_state["error"] = error


@when("I save an SBIN article with a 501 character headline")
def _save_overlong(news_state):
    try:
        news_state["repository"].save(
            _article("SBIN", "A" * 501, datetime.now(UTC) - timedelta(hours=1))
        )
    except Exception as error:  # noqa: BLE001 - captured for the assertion
        news_state["error"] = error


@then("I receive 2 articles")
def _receive_two(news_state):
    assert len(news_state["query"]) == 2


@then("I receive 5 articles")
def _receive_five(news_state):
    assert len(news_state["query"]) == 5


@then("I receive 1 article")
def _receive_one(news_state):
    assert len(news_state["query"]) == 1


@then("I receive no articles")
def _receive_none(news_state):
    assert news_state["query"] == []


@then("the articles are ordered newest first")
def _ordered_newest_first(news_state):
    published = [article.published_at for article in news_state["query"]]
    assert published == sorted(published, reverse=True)


@then("the first article is the most recent one")
def _first_is_newest(news_state):
    articles = news_state["query"]
    assert articles[0].published_at == max(a.published_at for a in articles)


@then('the article headline is "Recent Article"')
def _headline_is_recent(news_state):
    assert news_state["query"][0].headline == "Recent Article"


@then("the article is retrievable by ticker")
def _retrievable_by_ticker(news_state):
    ticker = news_state["saved"].ticker
    assert news_state["saved"] in news_state["repository"].find_by_ticker(
        ticker, limit=10, days=7
    )


@then("the article is retrievable by URL")
def _retrievable_by_url(news_state):
    assert (
        news_state["repository"].find_by_url(news_state["saved"].url)
        == news_state["saved"]
    )


@then("the save is rejected as an invalid publication date")
def _rejected_published_at(news_state):
    assert isinstance(news_state["error"], InvalidPublishedAtError)


@then("the save is rejected as an invalid headline")
def _rejected_headline(news_state):
    assert isinstance(news_state["error"], InvalidHeadlineError)
