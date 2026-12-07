"""The optional AI Task help: checked answers, fills gaps only, never breaks anything."""
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.cozify_han_dev import ai, describe


def test_clean_keeps_only_valid_values():
    assert ai.clean({"kind": "dryer", "when": "night", "minutes_min": 60, "minutes_max": 120}) == {
        "kind": "dryer", "when": "night", "minutes": [60.0, 120.0]}
    assert ai.clean({"kind": "spaceship", "when": "noon", "minutes_min": 0, "minutes_max": 99999}) == {}
    assert ai.clean({"minutes_min": 45}) == {"minutes": [45.0, 45.0]}
    assert ai.clean({"minutes_min": 90, "minutes_max": 30}) == {}
    assert ai.clean("nonsense") == {} and ai.clean(None) == {}


def test_the_words_win_and_the_ai_fills_the_gaps():
    # the word list understands "torktumlare"; the AI says oven. The words win.
    got = describe.understand("Torktumlaren", "", {"kind": "oven"})
    assert got["base"] == "dryer"
    # nothing in the words, so the AI gives the kind, the time of day and the length
    got = describe.understand("Xyzzy", "qwerty", {"kind": "kettle", "when": "day", "minutes": [2.0, 5.0]})
    assert got["base"] == "kettle" and got["hours"] and got["seconds"] == (120.0, 300.0)
    # without any AI answer the result is as before
    assert describe.understand("Xyzzy", "qwerty")["base"] is None


def test_the_ai_answer_makes_a_signature_and_shows_in_the_export():
    item = {"name": "Xyzzy", "model": "", "text": "qwerty", "ai": {"kind": "kettle"}}
    assert describe.summary([item])[0]["understood_as"] == "kettle"
    assert describe.summary([item])[0]["by_ai"] is True
    assert describe.summary([{"name": "Xyzzy", "text": "qwerty"}])[0]["by_ai"] is False


@pytest.mark.asyncio
async def test_off_means_no_call():
    hass = MagicMock()
    hass.services.async_call = AsyncMock()
    assert await ai.async_understand(hass, None, "Torktumlare", "", "går en timme") == {}
    assert await ai.async_understand(hass, "", "Torktumlare", "", "går en timme") == {}
    hass.services.async_call.assert_not_called()


@pytest.mark.asyncio
async def test_only_the_users_words_are_sent_and_the_answer_is_checked():
    hass = MagicMock()
    hass.services.async_call = AsyncMock(return_value={"data": {"kind": "dryer", "when": "night", "extra": "x"}})
    got = await ai.async_understand(hass, "ai_task.claude_ai_task", "Torktumlaren", "Bosch", "går på natten")
    assert got == {"kind": "dryer", "when": "night"}
    args = hass.services.async_call.call_args
    assert args.args[:2] == ("ai_task", "generate_data")
    data = args.args[2]
    assert data["entity_id"] == "ai_task.claude_ai_task"
    assert "Torktumlaren" in data["instructions"] and "Bosch" in data["instructions"]
    assert set(data) == {"entity_id", "task_name", "instructions", "structure"}
    assert args.kwargs == {"blocking": True, "return_response": True}


@pytest.mark.asyncio
async def test_a_failing_service_changes_nothing():
    hass = MagicMock()
    hass.services.async_call = AsyncMock(side_effect=RuntimeError("down"))
    assert await ai.async_understand(hass, "ai_task.x", "A", "", "text") == {}
    hass.services.async_call = AsyncMock(return_value=None)
    assert await ai.async_understand(hass, "ai_task.x", "A", "", "text") == {}


def test_the_model_profile_is_checked():
    good = '{"category": "microwave", "brand": "Bosch", "model": "FFL023MS2", "power_w": 1200, "phases": 1, "typical_minutes": 5}'
    assert ai.parse_profile(good) == {"kind": "microwave", "minutes": [5.0, 5.0]}
    assert ai.parse_profile('{"category":"sauna","typical_minutes":null}') == {"kind": "sauna_heater"}
    assert ai.parse_profile('{"category":"toaster"}') == {}            # no kind of ours for it
    assert ai.parse_profile('{"category":"dishwasher","typical_minutes":99999}') == {"kind": "dishwasher_heat"}
    assert ai.parse_profile('not json') == {} and ai.parse_profile("") == {} and ai.parse_profile("[1]") == {}
    assert ai.parse_profile(good + "\nextra line") == ai.parse_profile(good)


@pytest.mark.asyncio
async def test_the_own_model_gets_one_user_message(monkeypatch):
    seen = {}

    async def fake(hass, url, name, content):
        seen.update(url=url, name=name, content=content)
        return '{"category":"kettle","brand":null,"model":null,"power_w":2000,"phases":1,"typical_minutes":3}'
    monkeypatch.setattr(ai, "_post", fake)
    got = await ai.async_understand(MagicMock(), None, "Teekeitin", "", "kuumentaa vettä", "http://x:8080", "eurollm")
    assert got == {"kind": "kettle", "minutes": [3.0, 3.0]}
    assert seen["content"].startswith(ai.LM_INSTRUCTION + "\n\n") and "Teekeitin" in seen["content"]
    assert seen["url"] == "http://x:8080" and seen["name"] == "eurollm"


@pytest.mark.asyncio
async def test_the_ai_task_wins_over_the_own_model_and_a_failing_server_changes_nothing(monkeypatch):
    async def boom(*a):
        raise OSError("unreachable")
    monkeypatch.setattr(ai, "_post", boom)
    assert await ai.async_understand(MagicMock(), None, "A", "", "text", "http://x:8080") == {}
    hass = MagicMock()
    hass.services.async_call = AsyncMock(return_value={"data": {"kind": "oven"}})
    assert await ai.async_understand(hass, "ai_task.x", "A", "", "text", "http://x:8080") == {"kind": "oven"}
    assert await ai.async_understand(MagicMock(), None, "A", "", "text", None) == {}      # off


@pytest.mark.asyncio
async def test_a_slow_or_empty_answer_is_no_answer(monkeypatch):
    async def empty(*a):
        return ""
    monkeypatch.setattr(ai, "_post", empty)
    got, raw, secs = await ai.async_language_model(MagicMock(), "http://x", "", "text")
    assert got == {} and raw == "" and secs >= 0


@pytest.mark.asyncio
async def test_the_request_to_the_server_has_the_agreed_shape(hass, aioclient_mock):
    aioclient_mock.post("http://lm.test:8080/v1/chat/completions", json={
        "choices": [{"message": {"content": '{"category":"fridge","typical_minutes":null}'}}]})
    got, raw, _ = await ai.async_language_model(hass, "http://lm.test:8080/", "m", "Kylskåp")
    assert got == {"kind": "fridge"}
    body = aioclient_mock.mock_calls[0][2]
    assert body["temperature"] == 0 and body["max_tokens"] == 160 and body["stream"] is False
    assert [m["role"] for m in body["messages"]] == ["user"]         # no system message
    assert body["messages"][0]["content"].endswith("\n\nKylskåp") and body["model"] == "m"
    aioclient_mock.clear_requests()
    aioclient_mock.post("http://lm.test:8080/v1/chat/completions", status=500)
    assert (await ai.async_language_model(hass, "http://lm.test:8080", "", "x"))[0] == {}
