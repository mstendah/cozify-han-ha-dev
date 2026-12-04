"""Learning from recorded history with Home Assistant's real recorder (1.2.0)."""
from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.const import CONF_HOST
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

from custom_components.cozify_han_dev.const import DOMAIN
from custom_components.cozify_han_dev.nilm_runtime import EVENT_DETECTED, EVENT_UNKNOWN

from .conftest import HOST


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock, enable_custom_integrations):
    """The recorder must be set up before hass in these tests."""
    yield


@pytest.fixture
def no_learning_setup_poll():
    """Keep the live poll from feeding the engine while the test controls history."""
    with patch("custom_components.cozify_han_dev.nilm_runtime.NilmRuntime.async_process",
               autospec=True, return_value=None):
        yield


async def test_learn_from_history_finds_past_cycle(
        recorder_mock, hass, mock_han, tmp_path, no_learning_setup_poll):
    mock_han()
    hass.config.config_dir = str(tmp_path)
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_HOST: HOST},
                            options={"appliance_learning": True, "update_interval": 10},
                            entry_id="hist_entry")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    ents = er.async_get(hass)
    l1, l2, l3 = (ents.async_get_entity_id("sensor", DOMAIN, f"hist_entry_pi_{i}") for i in (1, 2, 3))
    assert l1 and l2 and l3

    # Write a past "kettle" on L1: 100 W -> 2100 W for 3 minutes -> 100 W.
    base = dt_util.utcnow() - timedelta(hours=2)
    points = [(0, 100), (300, 2100), (480, 100)]
    attrs = {"unit_of_measurement": "W", "device_class": "power"}
    for offset, value in points:
        ts = (base + timedelta(seconds=offset)).timestamp()
        hass.states.async_set(l1, str(value), attrs, timestamp=ts)
        hass.states.async_set(l2, str(100 + offset % 7), attrs, timestamp=ts)
        hass.states.async_set(l3, str(100 + offset % 5), attrs, timestamp=ts)
        await hass.async_block_till_done()
    await async_wait_recording_done(hass)

    unknown = async_capture_events(hass, EVENT_UNKNOWN)
    detected = async_capture_events(hass, EVENT_DETECTED)
    result = await hass.services.async_call(
        DOMAIN, "learn_from_history", {"days": 1}, blocking=True, return_response=True)
    assert result["cycles_found"] == 1
    assert result["already_known"] == 0
    assert unknown == [] and detected == []                 # no notifications for old cycles

    again = await hass.services.async_call(
        DOMAIN, "learn_from_history", {"days": 1}, blocking=True, return_response=True)
    assert again["cycles_found"] == 0
    assert again["already_known"] == 1
