"""Tests for the handling of Home Assistant and library deprecations."""

import warnings
from unittest.mock import MagicMock

import pytest
from aiocoap import GET, NON, Message
from homeassistant.components.climate import ClimateEntity
from homeassistant.const import UnitOfTemperature

from custom_components.philips_airpurifier_coap import ignore_aioairctrl_mtype_warning
from custom_components.philips_airpurifier_coap.climate import PhilipsHeater
from custom_components.philips_airpurifier_coap.config_entry_data import ConfigEntryData
from custom_components.philips_airpurifier_coap.const import HEATER_TYPES, FanAttributes, PhilipsApi
from custom_components.philips_airpurifier_coap.model import DeviceInformation


def _build_message(module: str) -> list[str]:
    """Build a message the way aioairctrl does and return the logged warnings."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        ignore_aioairctrl_mtype_warning()
        exec("Message(code=GET, mtype=NON)", {"__name__": module, "Message": Message, "GET": GET, "NON": NON})
    return [str(warning.message) for warning in caught]


def test_only_aioairctrl_mtype_warning_is_ignored() -> None:
    """The filter hides aiocoap's real warning, but only for aioairctrl."""
    assert _build_message("aioairctrl.coap.client") == []
    assert len(_build_message("some.other.module")) == 1


@pytest.mark.skipif(
    not hasattr(ClimateEntity, "native_temperature_unit"),
    reason="native climate temperatures need Home Assistant 2026.11",
)
@pytest.mark.parametrize("heater", list(HEATER_TYPES))
def test_heater_uses_native_temperatures(heater: str, caplog: pytest.LogCaptureFixture) -> None:
    """The heater reports its temperatures without using deprecated members."""
    description = HEATER_TYPES[heater]
    status = {
        PhilipsApi.DEVICE_ID: "abc",
        PhilipsApi.WIFI_VERSION: "AWS_Philips_AIR@75.3",
        heater.partition("#")[0]: 22,
        description[FanAttributes.TEMPERATURE]: 19,
    }
    data = ConfigEntryData(
        device_information=DeviceInformation(host="192.0.2.1", mac=None, model="CX5120", name="Test", device_id="abc"),
        coordinator=MagicMock(status=status),
        latest_status=status,
        client=MagicMock(),
    )

    entity = PhilipsHeater(MagicMock(), MagicMock(), data, heater, {}, {}, {})

    assert entity.native_temperature_unit == UnitOfTemperature.CELSIUS
    assert entity.native_target_temperature == 22
    assert entity.native_current_temperature == 19
    assert "deprecated" not in caplog.text
