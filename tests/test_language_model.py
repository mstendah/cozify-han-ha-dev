"""Development only: the own language model (left out of the production build)."""
from unittest.mock import MagicMock

import pytest

from custom_components.cozify_han_dev import language_model as lm

OPTS = {"language_model_url": "http://x:8080", "language_model_name": "eurollm"}

def test_the_model_profile_is_checked():
    good = '{"category": "microwave", "brand": "Bosch", "model": "FFL023MS2", "power_w": 1200, "phases": 1, "typical_minutes": 5}'
    assert lm.parse_profile(good) == {"kind": "microwave", "minutes": [5.0, 5.0]}
    assert lm.parse_profile('{"category":"sauna","typical_minutes":null}') == {"kind": "sauna_heater"}
    assert lm.parse_profile('{"category":"toaster"}') == {}            # no kind of ours for it
    assert lm.parse_profile('{"category":"dishwasher","typical_minutes":99999}') == {"kind": "dishwasher_heat"}
    assert lm.parse_profile('not json') == {} and lm.parse_profile("") == {} and lm.parse_profile("[1]") == {}
    assert lm.parse_profile(good + "\nextra line") == lm.parse_profile(good)


@pytest.mark.asyncio
async def test_the_own_model_gets_one_user_message(monkeypatch):
    seen = {}

    async def fake(hass, url, name, content):
        seen.update(url=url, name=name, content=content)
        return '{"category":"kettle","brand":null,"model":null,"power_w":2000,"phases":1,"typical_minutes":3}'
    monkeypatch.setattr(lm, "_post", fake)
    got = await lm.async_understand_local(MagicMock(), OPTS, "Teekeitin", "", "kuumentaa vettä")
    assert got == {"kind": "kettle", "minutes": [3.0, 3.0]}
    assert seen["content"].startswith(lm.LM_INSTRUCTION + "\n\n") and "Teekeitin" in seen["content"]
    assert seen["url"] == "http://x:8080" and seen["name"] == "eurollm"


@pytest.mark.asyncio
async def test_a_failing_server_changes_nothing_and_no_address_means_off(monkeypatch):
    async def boom(*a):
        raise OSError("unreachable")
    monkeypatch.setattr(lm, "_post", boom)
    assert await lm.async_understand_local(MagicMock(), OPTS, "A", "", "text") == {}
    assert await lm.async_understand_local(MagicMock(), {}, "A", "", "text") == {}        # off


@pytest.mark.asyncio
async def test_a_slow_or_empty_answer_is_no_answer(monkeypatch):
    async def empty(*a):
        return ""
    monkeypatch.setattr(lm, "_post", empty)
    got, raw, secs = await lm.async_language_model(MagicMock(), "http://x", "", "text")
    assert got == {} and raw == "" and secs >= 0


@pytest.mark.asyncio
async def test_the_request_to_the_server_has_the_agreed_shape(hass, aioclient_mock):
    aioclient_mock.post("http://lm.test:8080/v1/chat/completions", json={
        "choices": [{"message": {"content": '{"category":"fridge","typical_minutes":null}'}}]})
    got, raw, _ = await lm.async_language_model(hass, "http://lm.test:8080/", "m", "Kylskåp")
    assert got == {"kind": "fridge"}
    body = aioclient_mock.mock_calls[0][2]
    assert body["temperature"] == 0 and body["max_tokens"] == 160 and body["stream"] is False
    assert [m["role"] for m in body["messages"]] == ["user"]         # no system message
    assert body["messages"][0]["content"].endswith("\n\nKylskåp") and body["model"] == "m"
    aioclient_mock.clear_requests()
    aioclient_mock.post("http://lm.test:8080/v1/chat/completions", status=500)
    assert (await lm.async_language_model(hass, "http://lm.test:8080", "", "x"))[0] == {}
