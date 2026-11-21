"""Unit tests for the deployment configuration contract.

Reference: openspec/changes/deploy-webapp/specs/deployment-configuration/spec.md
"""

from src.config import load_settings, parse_origins, SECRET_VARS

import pytest
pytestmark = pytest.mark.spec("deployment-configuration")


class TestParseOrigins:
    def test_empty_is_no_origins_not_wildcard(self):
        assert parse_origins("") == []
        assert parse_origins(None) == []

    def test_comma_separated_is_trimmed(self):
        assert parse_origins("https://a.example.com, https://b.example.com") == [
            "https://a.example.com",
            "https://b.example.com",
        ]

    def test_wildcard_is_preserved_only_when_explicit(self):
        assert parse_origins("*") == ["*"]
        assert parse_origins("") != ["*"]

    def test_blank_entries_are_dropped(self):
        assert parse_origins("https://a.example.com,,  ,https://b.example.com") == [
            "https://a.example.com",
            "https://b.example.com",
        ]


class TestLoadSettings:
    def test_defaults_are_safe(self):
        s = load_settings({})
        assert s.mode == "live"
        assert s.host == "0.0.0.0"
        assert s.port == 8000
        assert s.cors_allowed_origins == []
        assert s.mongodb_uri == ""
        assert s.redis_url == ""
        assert s.influxdb_url == ""

    def test_process_environment_overrides_defaults(self):
        s = load_settings(
            {
                "NSEAPP_MODE": "demo",
                "HOST": "127.0.0.1",
                "PORT": "9000",
                "CORS_ALLOWED_ORIGINS": "https://app.example.com",
                "MONGODB_URI": "mongodb://example",
            }
        )
        assert s.mode == "demo"
        assert s.host == "127.0.0.1"
        assert s.port == 9000
        assert s.cors_allowed_origins == ["https://app.example.com"]
        assert s.mongodb_uri == "mongodb://example"
        assert s.allow_any_origin is False

    def test_wildcard_requires_explicit_configuration(self):
        assert load_settings({}).allow_any_origin is False
        assert load_settings({"CORS_ALLOWED_ORIGINS": "*"}).allow_any_origin is True

    def test_invalid_int_falls_back_to_default(self):
        assert load_settings({"PORT": "not-a-number"}).port == 8000

    def test_empty_setting_is_treated_as_unconfigured(self):
        s = load_settings({"MONGODB_URI": "   "})
        assert s.mongodb_uri == ""
        assert s.store_configured("mongodb") is False

    def test_build_metadata_omits_unset_fields(self):
        meta = load_settings({"APP_VERSION": "2.3.4"}).build_metadata()
        assert meta == {"version": "2.3.4"}

        full = load_settings(
            {
                "APP_VERSION": "2.3.4",
                "GIT_COMMIT": "abc123",
                "BUILD_TIME": "2026-01-01T00:00:00Z",
            }
        ).build_metadata()
        assert full["commit"] == "abc123"
        assert full["build_time"] == "2026-01-01T00:00:00Z"


class TestSecretHandling:
    def test_redacted_hides_secret_values(self):
        s = load_settings(
            {
                "MONGODB_URI": "mongodb://user:pass@host/db",
                "REDIS_URL": "redis://:secret@host:6379",
                "INFLUXDB_TOKEN": "super-secret-token",
            }
        )
        redacted = s.redacted()
        rendered = repr(redacted)
        assert "user:pass" not in rendered
        assert "secret" not in rendered
        assert "super-secret-token" not in rendered
        assert redacted["mongodb_uri"] == "<set>"
        assert redacted["redis_url"] == "<set>"
        assert redacted["influxdb_token"] == "<set>"

    def test_secret_var_names_are_declared(self):
        assert "MONGODB_URI" in SECRET_VARS
        assert "REDIS_URL" in SECRET_VARS
        assert "INFLUXDB_TOKEN" in SECRET_VARS
