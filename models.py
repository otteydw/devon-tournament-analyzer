import re  # Added import
from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, EmailStr, HttpUrl, computed_field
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
        if not self.tournament_link:
            return "unknown"

        link_str = str(self.tournament_link)  # Convert HttpUrl to string for regex

        if self.hosting_provider == HostingProvider.ZYGARDEN:
            # Use the regex from participants.py for Zygarden links
            match = re.search(r"tournaments/([0-9a-fA-F-]+)", link_str)
            if match:
                return match.group(1)

        # Fallback for Dracoviz or if the Zygarden regex doesn't match
        # This part tries to find any UUID-like string or the last path segment
        if self.tournament_link.path:
            path_segments = [s for s in self.tournament_link.path.split("/") if s]
            for segment in path_segments:
                if len(segment) >= 30 and "-" in segment:  # Simple UUID check
                    return segment
            if path_segments:
                return path_segments[-1]

        return "unknown"


@dataclass
class Cup:
    name: str


class IdNamePair(BaseModel):
    id: str
    name: str


class Pokémon(BaseModel):
    id: str
    name: str
    isShadow: Optional[bool] = None
    dexNumber: Optional[int] = None
    isMega: Optional[bool] = None
    combatPower: Optional[int] = None


class ParticipantMeta(BaseModel):
    id: str
    name: str
    uri: Optional[str] = None
    cpLimit: Optional[int] = None
    rulesUri: Optional[str] = None
    slots: Optional[int] = None


class Participant(BaseModel):
    id: str
    name: str
    picture: Optional[str] = None
    timeZone: Optional[str] = None
    country: Optional[str] = None
    seed: Optional[int] = None
    isRosterRegistered: Optional[bool] = None
    meta: Optional[ParticipantMeta] = None
    roster: Optional[List[Pokémon]] = None


class TournamentDetails(BaseModel):
    id: str
    name: str
    meta: ParticipantMeta
    participants: List[Participant]

    format: Optional[IdNamePair] = None
    type: Optional[IdNamePair] = None
    phase: Optional[int] = None
    style: Optional[IdNamePair] = None
    details: Optional[str] = None
    startDate: Optional[datetime] = None
    timeZone: Optional[str] = None
    removedParticipants: List[Participant] = []
    isAdmin: Optional[bool] = None
    admins: List[Participant] = []
    status: Optional[str] = None
    nextStatus: Optional[str] = None
    bestOfX: Optional[int] = None
    playAllBattles: Optional[bool] = None
    maximumParticipants: Optional[int] = None
    roundTimer: Optional[int] = None
    teamRosterTimer: Optional[int] = None
    battlePartyTimer: Optional[int] = None
    matchupRevealTimer: Optional[int] = None
    autoProgressRounds: Optional[bool] = None
    registerCp: Optional[bool] = None
    registerHp: Optional[bool] = None
    registerShiny: Optional[bool] = None
    registerBuddyStatus: Optional[bool] = None
    registerMoves: Optional[bool] = None
    registerPurified: Optional[bool] = None
    registerNickname: Optional[bool] = None
    round: Optional[int] = None
    roundStarted: Optional[datetime] = None
    roundEnds: Optional[datetime] = None
    communityLink: Optional[str] = None
    isPublic: Optional[bool] = None
