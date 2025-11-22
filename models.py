from datetime import datetime
from typing import Optional

from pydantic import EmailStr, HttpUrl
from pydantic.dataclasses import dataclass


@dataclass
class Tournament:
    discord_username: str
    tournament_link: HttpUrl
    meta: str
    community: str
    entry_date: datetime  # Moved before email
    email: Optional[EmailStr] = None
