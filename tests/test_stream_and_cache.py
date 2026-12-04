"""Fewer requests to the HAN (cached slow endpoints) and the optional live stream (1.3.0)."""
import asyncio
from datetime import timedelta
from unittest.mock import patch

from homeassistant.const import CONF_HOST
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.cozify_han_dev.const import DOMAIN
from custom_components.cozify_han_dev.stream import SseParser

from .conftest import HOST

POWER_L1 = "sensor.cozify_han_dev_power_import_l1"
SOURCE = "sensor.cozify_han_dev_data_source"
LAST_UPDATE = "sensor.cozify_han_dev_last_update"


def _calls(aioclient_mock, path):
    return [c for c in aioclient_mock.mock_calls if str(c[1]).endswith(path)]


async def _setup(hass, options=None):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_HOST: HOST}, options=options or {},
                            entry_id="stream_entry")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


# --- caching --------------------------------------------------------------

async def test_slow_endpoints_are_not_read_on_every_poll(hass, mock_han):
    aioclient_mock = mock_han()
    await _setup(hass)
    for i in range(5):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=6 * (i + 1)))
        await hass.async_block_till_done()
    assert len(_calls(aioclient_mock, "/meter")) >= 5
    assert len(_calls(aioclient_mock, "/configuration")) == 1
    # /han is also read once at startup for the device info
    assert len(_calls(aioclient_mock, "/han")) == 2

    with patch("custom_components.cozify_han_dev.sensor.monotonic", return_value=10**9):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=400))
        await hass.async_block_till_done()
    assert len(_calls(aioclient_mock, "/configuration")) == 2


# --- SSE parser -------------------------------------------------------------

def test_sse_parser():
    p = SseParser()
    lines = [": keep-alive", "event: HAN_METER_MESSAGE", 'data: {"type":"HAN_METER_MESSAGE",',
             'data: "ts":1}', "", "", "data: plain", ""]
    out = [m for m in (p.feed(line + "\n") for line in lines) if m]
    assert out == [("HAN_METER_MESSAGE", '{"type":"HAN_METER_MESSAGE",\n"ts":1}'), ("message", "plain")]


# --- live stream ------------------------------------------------------------

def _meter_message(p1, ts_ms):
    return ('event: HAN_METER_MESSAGE\ndata: {"type":"HAN_METER_MESSAGE","ts":%d,"ic":1000.5,"ec":0,'
            '"ric":0,"rec":0,"p":[%d,%d,200,200],"pi":[%d,%d,200,200],"pe":[0,0,0,0],'
            '"r":[0,0,0,0],"ri":[0,0,0,0],"re":[0,0,0,0],"u":[230,231,232],"i":[1,1,1]}\n\n'
            % (ts_ms, p1 + 400, p1, p1 + 400, p1))


async def test_option_off_never_opens_the_stream(hass, mock_han):
    aioclient_mock = mock_han()
    aioclient_mock.get(f"http://{HOST}/sse", text=_meter_message(999, 1735682400000))
    await _setup(hass)
    await asyncio.sleep(0)
    assert _calls(aioclient_mock, "/sse") == []
    assert hass.states.get(SOURCE) is None


async def test_stream_feeds_the_sensors(hass, mock_han):
    aioclient_mock = mock_han()
    body = _meter_message(1234, 1735682460000)
    aioclient_mock.get(f"http://{HOST}/sse", text=body, headers={"Content-Type": "text/event-stream"})
    with patch("custom_components.cozify_han_dev.stream.RETRY_MIN_S", 3600):
        await _setup(hass, {"prefer_sse": True})
        for _ in range(5):
            await asyncio.sleep(0)
        await hass.async_block_till_done()
    assert len(_calls(aioclient_mock, "/sse")) == 1
    assert hass.states.get(POWER_L1).state == "1234.0"
    assert hass.states.get(LAST_UPDATE).state.startswith("2024-12-31T22:01:00")   # ms timestamp
    src = hass.states.get(SOURCE)
    assert src.attributes["stream_messages"] == 1


async def test_firmware_without_sse_falls_back_to_polling(hass, mock_han):
    aioclient_mock = mock_han()
    aioclient_mock.get(f"http://{HOST}/sse", status=404)
    await _setup(hass, {"prefer_sse": True})
    for _ in range(5):
        await asyncio.sleep(0)
    await hass.async_block_till_done()
    src = hass.states.get(SOURCE)
    assert src.state == "polling"
    assert src.attributes["stream_status"] == "unsupported"
    assert hass.states.get(POWER_L1).state == "200.0"       # from /meter polling
    before = len(_calls(aioclient_mock, "/meter"))
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=30))
    await hass.async_block_till_done()
    assert len(_calls(aioclient_mock, "/meter")) > before
