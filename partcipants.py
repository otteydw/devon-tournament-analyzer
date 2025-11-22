# ssh -D 1080 frogpond
# curl -s -x socks5h://localhost:1080 https://api.zygarden.gg/api/v1/tournament/019a2d90-df98-4a3a-a883-362f67ba76c2 \
#            | jq '.participants[] | {id: .id, name: .name}'

import csv
import logging
import re
from collections import defaultdict
from datetime import datetime
from pprint import pprint
from time import sleep

import requests_cache
from dateutil import parser

# BEGIN Logging configuration
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

logfile = logging.FileHandler("zygarden_participants.log")
logfile.setLevel(logging.INFO)
fileformat = logging.Formatter("%(asctime)s:%(levelname)s:%(message)s")
logfile.setFormatter(fileformat)
logger.addHandler(logfile)

stream = logging.StreamHandler()
stream.setLevel(logging.DEBUG)
logger.addHandler(stream)
# END Logging Configuration

# Set up a cached session
session = requests_cache.CachedSession(
    "zygarden_cache",
    expire_after=86400,  # cache expires in 1 day
)

# Use SOCKS5 proxy
session.proxies = {
    "http": "socks5h://localhost:1080",
    "https": "socks5h://localhost:1080",
}


def tournaments(csv_file, after_date):
    """Extract Zygarden tournament IDs submitted after `after_date`.

    Args:
        csv_file (str): Path to the CSV file.
        after_date (str or datetime): Only consider tournaments after this date.
            Can be a string in YYYY-MM-DD format or a datetime object.

    Returns:
        List[str]: List of tournament IDs (UUIDs) submitted after `after_date`.
    """
    # Convert after_date to datetime if it’s a string
    if isinstance(after_date, str):
        after_date = datetime.strptime(after_date, "%Y-%m-%d")

    tournament_ids = []

    # Regex to extract the tournament ID from the Zygarden URL
    id_regex = re.compile(r"https://zygarden\.gg/tournaments/([0-9a-fA-F-]+)")

    with open(csv_file, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Parse the submission date
            entry_date_str = row.get("Entry Date") or row.get("Entry Date".strip())
            if not entry_date_str:
                continue

            try:
                entry_date = parser.parse(entry_date_str)
            except (ValueError, TypeError):
                logger.debug(f"Invalid date format: {entry_date_str}")
                continue

            if entry_date >= after_date:
                url = row.get("Please submit the Zygarden link for your tournament in the space below.")
                if not url:
                    logger.debug("No URL found")
                    continue

                match = id_regex.search(url)
                if not match:
                    logger.debug(f"No tournament ID found in url {url}")
                    continue
                tournament_ids.append(match.group(1))

    return tournament_ids


def fetch_participants(tournament_ids):
    """
    Query Zygarden API for a list of tournament IDs and return participant info.

    Args:
        tournament_ids (list[str]): List of tournament UUIDs.

    Returns:
        dict[str, list[dict]]: Mapping from tournament ID to list of participants.
            Each participant is a dict with "id" and "name".
    """
    results = {}
    base_url = "https://api.zygarden.gg/api/v1/tournament/"

    for tid in tournament_ids:
        url = f"{base_url}{tid}"
        try:
            response = session.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            participants = [{"id": p["id"], "name": p["name"]} for p in data.get("participants", [])]
            logger.info(f"Found {len(participants)} participants in {tid}")
            # logger.debug(f"Participants: {participants}")
            pprint(participants)
            results[tid] = participants
            sleep(0.5)
        except Exception as e:
            print(f"Error fetching {tid}: {e}")
            results[tid] = []

    return results


# -----------------------------
# Step 3: Build username → tournaments mapping
# -----------------------------
def map_users_to_tournaments(participants_data):
    user_map = defaultdict(set)  # username -> set of tournament IDs
    for tid, participants in participants_data.items():
        for p in participants:
            user_map[p["name"]].add(tid)
    return user_map


# -----------------------------
# Step 4: Output sorted list
# -----------------------------
def print_users(user_map, sort_by_count=False):
    if sort_by_count:
        # Sort by number of tournaments (descending), then alphabetically
        sorted_users = sorted(user_map.items(), key=lambda x: (-len(x[1]), x[0].lower()))
    else:
        # Sort alphabetically
        sorted_users = sorted(user_map.items(), key=lambda x: x[0].lower())

    for username, tournaments in sorted_users:
        print(f"{username}: {len(tournaments)} tournaments")
    print(f"\nTotal unique users: {len(user_map)}")


if __name__ == "__main__":
    # ids = tournaments("wpforms-1670-Rank-Submission-Form-2025-11-22-17-03-20.csv", "2025-09-23")
    # print(ids)

    # tournament_ids = ["019a2d90-df98-4a3a-a883-362f67ba76c2"]
    # participants_data = fetch_participants(tournament_ids)

    # for tid, participants in participants_data.items():
    #     print(f"Tournament {tid}:")
    #     for p in participants:
    #         print(f"  {p['id']} - {p['name']}")

    csv_file = "wpforms-1670-Rank-Submission-Form-2025-11-22-17-03-20.csv"
    ids = tournaments(csv_file, "2025-09-23")
    logger.info(f"Found {len(ids)} tournaments")
    # participants_data = fetch_participants(ids)

    # logger.info(f"Found {len(participants_data)} participants")
    # user_map = map_users_to_tournaments(participants_data)

    # print("=== Alphabetical ===")
    # print_users(user_map, sort_by_count=False)

    # print("\n=== By tournament count ===")
    # print_users(user_map, sort_by_count=True)
