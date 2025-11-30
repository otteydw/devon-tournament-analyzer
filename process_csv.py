import csv
import re
from collections import defaultdict
from datetime import datetime
from typing import List

import zygarden_api
from models import HostingProvider, Tournament


def parse_tournaments_csv(file_path: str) -> List[Tournament]:
    tournaments: List[Tournament] = []
    seen_tournament_ids: set[str] = set()  # To track unique tournament IDs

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

                current_tournament_id = tournament.tournament_id
                if current_tournament_id == "unknown":
                    print(
                        f"WARNING: Tournament link '{tournament.tournament_link}' did not yield a valid tournament ID. "
                        f"Processing anyway, but this might lead to unexpected behavior if multiple 'unknown' IDs are "
                        f"present. Row: {row}"
                    )

                if current_tournament_id in seen_tournament_ids:
                    print(
                        f"WARNING: Skipping duplicate tournament with ID '{current_tournament_id}' "
                        f"from link '{tournament.tournament_link}' in row: {row}"
                    )
                    continue

                tournaments.append(tournament)
                seen_tournament_ids.add(current_tournament_id)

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


def generate_html_report(
    overall_stats,
    per_cup_stats,
    total_tournaments,
    zygarden_count,
    dracoviz_count,
    other_failed_count,
    filename="tournament_stats.html",
):
    """Generates an HTML report from the aggregated stats."""

    # --- CSS for styling ---
    html_style = """
    <style>
        body { font-family: sans-serif; margin: 2em; }
        h1, h2, h3, h4 { color: #333; }
        table { border-collapse: collapse; width: 100%; max-width: 600px; margin-bottom: 2em; }
        th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
        th { background-color: #f2f2f2; }
        details summary { cursor: pointer; }
        .container { display: flex; flex-wrap: wrap; gap: 2em; }
        .stats-section { flex: 1 1 45%; }
        .toc { list-style-type: none; padding-left: 0; }
    </style>
    """

    # --- Report Summary Section ---
    summary_html = "<h2>Report Summary</h2>"
    summary_html += "<ul>"
    summary_html += f"<li>Total tournaments processed (after date filter): {total_tournaments}</li>"
    summary_html += f"<li>Zygarden tournaments with stats: {zygarden_count}</li>"
    summary_html += f"<li>Dracoviz tournaments skipped: {dracoviz_count}</li>"
    summary_html += f"<li>Other failed/skipped tournaments: {other_failed_count}</li>"
    summary_html += "</ul>"

    # --- Table of Contents ---
    sorted_cups = sorted(per_cup_stats.keys())
    toc_html = "<h2>Table of Contents</h2>"
    toc_html += "<ul class='toc'>"
    toc_html += '<li><a href="#overall">Overall Statistics</a></li>'
    for cup_name in sorted_cups:
        cup_id = cup_name.replace(" ", "-")
        toc_html += f'<li><a href="#{cup_id}">{cup_name}</a></li>'
    toc_html += "</ul>"

    # --- Overall Stats Section ---
    overall_html = "<details open>"
    overall_html += '<summary><h2 id="overall">Overall Statistics</h2></summary>'

    sorted_by_name = sorted(overall_stats.items(), key=lambda x: x[0].lower())
    sorted_by_count = sorted(overall_stats.items(), key=lambda x: (-len(x[1]), x[0].lower()))

    overall_html += f"<p>Total unique users: {len(overall_stats)}</p>"
    overall_html += "<div class='container'>"

    overall_html += (
        "<div class='stats-section'><h3>Sorted by Username</h3>" "<table><tr><th>Username</th><th>Tournaments</th></tr>"
    )
    for username, tournaments in sorted_by_name:
        overall_html += f"<tr><td>{username}</td><td>{len(tournaments)}</td></tr>"
    overall_html += "</table></div>"

    overall_html += (
        "<div class='stats-section'><h3>Sorted by Tournament Count</h3>"
        "<table><tr><th>Username</th><th>Tournaments</th></tr>"
    )
    for username, tournaments in sorted_by_count:
        overall_html += f"<tr><td>{username}</td><td>{len(tournaments)}</td></tr>"
    overall_html += "</table></div>"

    overall_html += "</div></details>"

    # --- Per-Cup Stats Section ---
    per_cup_html = "<h2>Per-Cup Statistics</h2>"

    for cup_name in sorted_cups:
        cup_id = cup_name.replace(" ", "-")
        cup_stats = per_cup_stats[cup_name]
        per_cup_html += f"<details><summary><h3 id='{cup_id}'>{cup_name}</h3></summary>"

        cup_sorted_by_name = sorted(cup_stats.items(), key=lambda x: x[0].lower())
        cup_sorted_by_count = sorted(cup_stats.items(), key=lambda x: (-len(x[1]), x[0].lower()))

        per_cup_html += f"<p>Total unique users in this cup: {len(cup_stats)}</p>"
        per_cup_html += "<div class='container'>"

        per_cup_html += (
            "<div class='stats-section'><h4>Sorted by Username</h4>"
            "<table><tr><th>Username</th><th>Tournaments</th></tr>"
        )
        for username, tournaments in cup_sorted_by_name:
            per_cup_html += f"<tr><td>{username}</td><td>{len(tournaments)}</td></tr>"
        per_cup_html += "</table></div>"

        per_cup_html += (
            "<div class='stats-section'><h4>Sorted by Tournament Count</h4>"
            "<table><tr><th>Username</th><th>Tournaments</th></tr>"
        )
        for username, tournaments in cup_sorted_by_count:
            per_cup_html += f"<tr><td>{username}</td><td>{len(tournaments)}</td></tr>"
        per_cup_html += "</table></div>"

        per_cup_html += "</div></details>"

    # --- Final HTML Document ---
    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Tournament Statistics</title>
        {html_style}
    </head>
    <body>
        <h1>Tournament Participant Statistics</h1>
        {summary_html}
        {toc_html}
        {overall_html}
        {per_cup_html}
    </body>
    </html>
    """

    with open(filename, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"\nReport generated: {filename}")


if __name__ == "__main__":
    csv_file_path = "wpforms-1670-Rank-Submission-Form-2025-11-22-17-03-20.csv"
    try:
        # --- 1. Parse and Filter Initial Tournament List ---
        all_tournaments = parse_tournaments_csv(csv_file_path)
        print(f"Successfully parsed {len(all_tournaments)} tournaments from CSV.")

        min_date = datetime(2025, 9, 23)
        filtered_tournaments = filter_tournaments_by_date(all_tournaments, min_date)
        print(f"Found {len(filtered_tournaments)} tournaments submitted on or after {min_date.strftime('%B %d, %Y')}.")

        # --- 2. Fetch Details for Zygarden Tournaments ---
        print("\n--- Fetching Zygarden Tournament Details ---")
        fetched_tournament_details = []
        skipped_dracoviz_count = 0
        failed_zygarden_count = 0

        for tournament in filtered_tournaments:
            if tournament.hosting_provider == HostingProvider.ZYGARDEN:
                try:
                    details = zygarden_api.get_tournament_details(tournament.tournament_id)
                    fetched_tournament_details.append(details)
                    print(f"  Successfully fetched: {tournament.community} ({tournament.tournament_id})")
                except Exception as e:
                    failed_zygarden_count += 1
                    print(f"  Could not fetch details for {tournament.community} ({tournament.tournament_id}): {e}")

            elif tournament.hosting_provider == HostingProvider.DRACOVIZ:
                skipped_dracoviz_count += 1
                print(f"  Skipping Dracoviz tournament: {tournament.community} ({tournament.tournament_id})")

        # --- 3. Aggregate Statistics ---
        print("\n--- Aggregating Statistics ---")
        overall_user_tournaments = defaultdict(set)
        per_cup_user_tournaments = defaultdict(lambda: defaultdict(set))

        for details in fetched_tournament_details:
            cup_name = details.meta.name
            for participant in details.participants:
                overall_user_tournaments[participant.name].add(details.id)
                per_cup_user_tournaments[cup_name][participant.name].add(details.id)

        print("Aggregation complete.")

        # --- 4. Generate HTML Report ---
        generate_html_report(
            overall_user_tournaments,
            per_cup_user_tournaments,
            total_tournaments=len(filtered_tournaments),
            zygarden_count=len(fetched_tournament_details),
            dracoviz_count=skipped_dracoviz_count,
            other_failed_count=failed_zygarden_count,
        )

    except ValueError as e:
        print(f"Error: {e}")
    except FileNotFoundError:
        print(f"Error: CSV file not found at {csv_file_path}")
