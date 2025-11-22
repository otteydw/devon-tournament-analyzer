import requests
import requests_cache
from pydantic import ValidationError  # Import ValidationError

from models import TournamentDetails  # Updated imports

# --- Cache Setup ---
# Use a SQLite backend for persistent caching.
# This will create a 'zygarden_cache.sqlite' file.
requests_cache.install_cache("zygarden_cache", backend="sqlite", expire_after=3600)


# --- Zygarden API Interaction ---


def get_tournament_details(tournament_id: str) -> TournamentDetails:
    """
    Fetches the details for a given Zygarden tournament.

    Args:
        tournament_id: The ID of the tournament.

    Returns:
        A TournamentDetails object.

    Raises:
        requests.exceptions.RequestException: For network-related errors.
        ValueError: If the response is not valid JSON or doesn't match the expected structure.
        ValidationError: If the JSON data does not conform to the TournamentDetails model.
    """
    api_url = f"https://api.zygarden.gg/api/v1/tournament/{tournament_id}"

    response = requests.get(api_url)
    response.raise_for_status()  # Raise an exception for bad status codes (4xx or 5xx)

    try:
        data = response.json()
        return TournamentDetails.model_validate(data)  # Use model_validate for Pydantic v2

    except (requests.exceptions.JSONDecodeError, ValueError, ValidationError) as e:
        raise ValueError(f"Failed to parse tournament details from API response: {e}") from e
