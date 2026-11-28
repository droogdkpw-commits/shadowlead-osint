"""Pluggable lead collectors for ShadowLead-OSINT."""

from shadowlead.collectors.base import Collector
from shadowlead.collectors.demo import DemoCollector
from shadowlead.collectors.yandex_maps import YandexMapsCollector

__all__ = ["Collector", "DemoCollector", "YandexMapsCollector"]
