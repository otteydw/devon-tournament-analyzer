from datetime import datetime
from enum import Enum
from typing import Optional
from urllib.parse import urlparse

from pydantic import EmailStr, HttpUrl, computed_field
from pydantic.dataclasses import dataclass


class HostingProvider(str, Enum):
    ZYGARDEN = "zygarden"
    DRACOVIZ = "dracoviz"
    UNKNOWN = "unknown"


@dataclass
class Tournament:
    discord_username: str
    tournament_link: HttpUrl
    meta: str
    community: str
    entry_date: datetime
    email: Optional[EmailStr] = None

    @computed_field
    @property
    def hosting_provider(self) -> HostingProvider:
        """Determines the hosting provider from the tournament link."""
        if self.tournament_link:
            hostname = self.tournament_link.host
            if hostname:
                if 'zygarden' in hostname:
                    return HostingProvider.ZYGARDEN
                elif 'dracoviz' in hostname:
                    return HostingProvider.DRACOVIZ
        return HostingProvider.UNKNOWN
