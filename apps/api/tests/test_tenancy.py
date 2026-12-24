import json

import pytest
from fastapi.testclient import TestClient

from raeburnai_executive.config import get_settings
from raeburnai_executive.main import app

KEYS = json.dumps({"key-acme": "Acme", "key-beta": "Beta"})


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("RAEBURNAI_TENANT_KEYS_JSON", KEYS)
    get_settings.cache_clear()
    yield TestClient(app)
    get_settings.cache_clear()


def briefing(client, key, organisation):
    headers = {"X-API-Key": key} if key else {}
    return client.post("/v1/briefings/daily", json={"organisation": organisation}, headers=headers)


def test_each_key_reaches_only_its_own_organisation(client):
    assert briefing(client, "key-acme", "Acme").status_code == 200
    assert briefing(client, "key-acme", "Beta").status_code == 403
    assert briefing(client, "key-beta", "Acme").status_code == 403


def test_unknown_or_missing_key_is_refused(client):
    assert briefing(client, "nope", "Acme").status_code == 401
    assert briefing(client, None, "Acme").status_code == 401


def test_misconfiguration_fails_closed(client, monkeypatch):
    monkeypatch.setenv("RAEBURNAI_TENANT_KEYS_JSON", "not json")
    get_settings.cache_clear()
    assert briefing(client, "key-acme", "Acme").status_code == 503
