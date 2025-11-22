from datetime import datetime
from enum import Enum
from typing import Optional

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
                if "zygarden" in hostname:
                    return HostingProvider.ZYGARDEN
                elif "dracoviz" in hostname:
                    return HostingProvider.DRACOVIZ
        return HostingProvider.UNKNOWN

    @computed_field
    @property
    def tournament_id(self) -> str:
        """Extracts the tournament ID from the tournament link."""
        if self.tournament_link and self.tournament_link.path:
            path_segments = self.tournament_link.path.split("/")
            clean_segments = [s for s in path_segments if s]
            if "tournament" in clean_segments:
                try:
                    tournament_index = clean_segments.index("tournament")
                    if tournament_index + 1 < len(clean_segments):
                        return clean_segments[tournament_index + 1]
                except ValueError:
                    pass
            # Fallback for URLs where the ID might be the last segment if "tournament" isn't present
            # or for zygarden links like https://zygarden.gg/tournaments/019a4bf1-aa02-43da-b459-f03c5bcb3701
            if clean_segments and len(clean_segments[-1]) > 5:  # Basic check for UUID-like string length
                return clean_segments[-1]
                return "unknown"  # Or raise an error if an ID is always expected

        @dataclass
        class Cup:
            name: str
