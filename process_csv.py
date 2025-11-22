import csv
import re
from datetime import datetime
from typing import List

import zygarden_api
from models import HostingProvider, Tournament


def parse_tournaments_csv(file_path: str) -> List[Tournament]:
    tournaments: List[Tournament] = []

    header_mapping = {
        "Tournament Organizer's Discord username": "discord_username",
        "Please submit the Zygarden link for your tournament in the space below.": "tournament_link",
        "Which meta is this for?": "meta",
        "What community is this request for?": "community",
        "Email": "email",
        "Entry Date": "entry_date",
    }

    with open(file_path, mode="r", encoding="utf-8") as csv_file:
        csv_reader = csv.DictReader(csv_file)

        if not all(csv_header in csv_reader.fieldnames for csv_header in header_mapping.keys()):
            missing_headers = [h for h in header_mapping.keys() if h not in csv_reader.fieldnames]
            raise ValueError(f"Missing required CSV headers: {', '.join(missing_headers)}")

        for row in csv_reader:
            try:
                data = {}
                for csv_header, field_name in header_mapping.items():
                    value = row.get(csv_header)
                    if field_name == "tournament_link" and value:
                        match = re.search(r"https?://\S+", value)
                        data[field_name] = match.group(0) if match else value
                    elif field_name == "entry_date" and value:
                        data[field_name] = datetime.strptime(value, "%B %d, %Y %I:%M %p")
                    elif field_name == "email" and not value:
                        data[field_name] = None
                    else:
                        data[field_name] = value

                tournament = Tournament(**data)
                tournaments.append(tournament)
            except Exception as e:
                print(f"Error parsing row: {row} - {e}")
                continue

    return tournaments


def get_unique_cup_names(file_path: str) -> set[str]:
    cup_names = set()
    with open(file_path, mode="r", encoding="utf-8") as csv_file:
        csv_reader = csv.DictReader(csv_file)
        for row in csv_reader:
            cup_name = row.get("Which meta is this for?")
            if cup_name:
                cup_names.add(cup_name)
    return cup_names


def filter_tournaments_by_date(tournaments: List[Tournament], min_date: datetime) -> List[Tournament]:
    return [t for t in tournaments if t.entry_date >= min_date]


if __name__ == "__main__":
    csv_file_path = "wpforms-1670-Rank-Submission-Form-2025-11-22-17-03-20.csv"
    try:
        parsed_tournaments = parse_tournaments_csv(csv_file_path)
        for tournament in parsed_tournaments[:5]:
            print(
                f"{tournament},"
                f" hosting_provider={tournament.hosting_provider},"
                f" tournament_id={tournament.tournament_id}"
            )
        print(f"\nSuccessfully parsed {len(parsed_tournaments)} tournaments.")

        print("\n--- Unique Cup Names ---")
        unique_cups = get_unique_cup_names(csv_file_path)
        for cup_name in sorted(list(unique_cups)):
            print(cup_name)
        print(f"\nFound {len(unique_cups)} unique cup names.")

        # Demonstrate filtering by date
        sample_min_date = datetime(2025, 9, 23)  # Updated date as requested
        print(f"\n--- Tournaments submitted on or after {sample_min_date.strftime('%B %d, %Y')} ---")
        filtered_tournaments = filter_tournaments_by_date(parsed_tournaments, sample_min_date)
        for tournament in filtered_tournaments[:5]:  # Print first 5 filtered for brevity
            print(
                f"{tournament},"
                f" hosting_provider={tournament.hosting_provider},"
                f" tournament_id={tournament.tournament_id}"
            )
        print(
            f"\nFound {len(filtered_tournaments)} tournaments submitted on or after "
            f"{sample_min_date.strftime('%B %d, %Y')}."
        )

        # --- Process Tournament Participants ---
        print("\n--- Processing Tournament Participants ---")

        for tournament in filtered_tournaments:
            if tournament.hosting_provider == HostingProvider.ZYGARDEN:
                print(
                    f"\nFetching details for Zygarden tournament: {tournament.community} ({tournament.tournament_id})"
                )
                try:
                    tournament_details = zygarden_api.get_tournament_details(tournament.tournament_id)
                    participants = tournament_details.participants
                    if participants:
                        print(f"  Found {len(participants)} participants:")
                        for i, participant in enumerate(participants[:10]):  # Print first 10
                            print(f"    {i+1}. {participant.name}")
                        if len(participants) > 10:
                            print("    ...")
                    else:
                        print("  No participants found.")
                except Exception as e:
                    print(f"  Could not fetch details: {e}")

            elif tournament.hosting_provider == HostingProvider.DRACOVIZ:
                print(
                    f"\nSkipping Dracoviz tournament: {tournament.community} "
                    f"({tournament.tournament_id}) - User details not available."
                )

    except ValueError as e:
        print(f"Error: {e}")
    except FileNotFoundError:
        print(f"Error: CSV file not found at {csv_file_path}")
