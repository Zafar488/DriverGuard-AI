from __future__ import annotations

from abc import ABC, abstractmethod

from .schemas import Location


class GPSProvider(ABC):
    @abstractmethod
    def read(self) -> Location:
        raise NotImplementedError


class ConfiguredGPSProvider(GPSProvider):
    """Adapter boundary for real hardware integrations; no fake real data."""

    def __init__(self, reader) -> None:
        self.reader = reader

    def read(self) -> Location:
        payload = self.reader()
        return Location.model_validate(payload)
