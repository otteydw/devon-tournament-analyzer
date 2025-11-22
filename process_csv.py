import csv
import re
from datetime import datetime
from typing import List

from models import Tournament # Assuming models.py is in the same directory


def parse_tournaments_csv(file_path: str) -> List[Tournament]:
    tournaments: List[Tournament] = []
    
    # Mapping from CSV headers to Tournament dataclass fields
    header_mapping = {
        "Tournament Organizer's Discord username": "discord_username",
        "Please submit the Zygarden link for your tournament in the space below.": "tournament_link",
        "Which meta is this for?": "meta",
        "What community is this request for?": "community",
        "Email": "email",
        "Entry Date": "entry_date",
    }

    with open(file_path, mode='r', encoding='utf-8') as csv_file:
        csv_reader = csv.DictReader(csv_file)
        
        # Validate headers
        if not all(csv_header in csv_reader.fieldnames for csv_header in header_mapping.keys()):
            missing_headers = [h for h in header_mapping.keys() if h not in csv_reader.fieldnames]
            raise ValueError(f"Missing required CSV headers: {', '.join(missing_headers)}")

        for row in csv_reader:
            try:
                # Prepare data for dataclass instantiation, mapping CSV headers to dataclass field names
                data = {}
                for csv_header, field_name in header_mapping.items():
                    value = row.get(csv_header)
                    if field_name == "tournament_link" and value:
                        match = re.search(r'https?://\S+', value)
                        if match:
                            data[field_name] = match.group(0)
                        else:
                            data[field_name] = value
                    elif field_name == "entry_date" and value:
                        # Date format: "November 21, 2025 3:45 am"
                        data[field_name] = datetime.strptime(value, "%B %d, %Y %I:%M %p")
                    elif field_name == "email" and not value:
                        # Handle empty email as None
                        data[field_name] = None
                    else:
                        data[field_name] = value

                tournament = Tournament(**data)
                tournaments.append(tournament)
            except Exception as e:
                print(f"Error parsing row: {row} - {e}")
                # Depending on requirements, you might want to skip the row, log more, or re-raise
                continue
                
    return tournaments

if __name__ == "__main__":
    csv_file_path = "wpforms-1670-Rank-Submission-Form-2025-11-22-17-03-20.csv"
    try:
        parsed_tournaments = parse_tournaments_csv(csv_file_path)
        for tournament in parsed_tournaments[:5]: # Print first 5 for brevity
            print(tournament)
        print(f"\nSuccessfully parsed {len(parsed_tournaments)} tournaments.")
    except ValueError as e:
        print(f"Error: {e}")
    except FileNotFoundError:
        print(f"Error: CSV file not found at {csv_file_path}")
