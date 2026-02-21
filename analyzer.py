import argparse
import csv
import re
import sys
from collections import defaultdict
from datetime import datetime
from typing import List

from loguru import logger
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import zygarden_api
from models import HostingProvider, Tournament


def parse_tournaments_csv(file_path: str) -> List[Tournament]:
    """Parses tournament data from the given CSV file."""
    tournaments: List[Tournament] = []
    seen_tournament_ids: set[str] = set()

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
        fieldnames = csv_reader.fieldnames or []
        if not all(h in fieldnames for h in header_mapping.keys()):
            missing_headers = [h for h in header_mapping.keys() if h not in fieldnames]
            raise ValueError(f"Missing required CSV headers: {', '.join(missing_headers)}")

        for row in csv_reader:
            try:
                data = {field: row.get(header) for header, field in header_mapping.items()}
                if data.get("tournament_link"):
                    match = re.search(r"https?://\S+", data["tournament_link"])
                    data["tournament_link"] = match.group(0) if match else data["tournament_link"]
                if data.get("entry_date"):
                    data["entry_date"] = datetime.strptime(data["entry_date"], "%B %d, %Y %I:%M %p")
                if "email" in data and not data["email"]:
                    data["email"] = None

                tournament = Tournament(**data)
                if tournament.tournament_id == "unknown":
                    logger.warning(
                        f"Tournament link '{tournament.tournament_link}' did not yield a valid tournament ID. "
                        f"Processing anyway, but this might lead to unexpected behavior if multiple 'unknown' IDs are "
                        f"present. Row: {row}"
                    )
                if tournament.tournament_id in seen_tournament_ids:
                    logger.warning(
                        f"Skipping duplicate tournament with ID '{tournament.tournament_id}' "
                        f"from link '{tournament.tournament_link}' in row: {row}"
                    )
                    continue

                tournaments.append(tournament)
                seen_tournament_ids.add(tournament.tournament_id)
            except Exception as e:
                logger.error(f"Error parsing row: {row} - {e}")
                continue
    return tournaments


def filter_tournaments_by_date(tournaments: List[Tournament], min_date: datetime) -> List[Tournament]:
    """Filters a list of tournaments to include only those on or after a minimum date."""
    return [t for t in tournaments if t.entry_date and t.entry_date >= min_date]


def generate_pdf_report(
    overall_stats,
    per_cup_stats,
    total_tournaments,
    zygarden_count,
    dracoviz_count,
    other_failed_count,
    id_to_organizer_map,
    filename="tournament_stats.pdf",
):
    """Generates a PDF report using ReportLab."""
    doc = SimpleDocTemplate(filename, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()

    story.append(Paragraph("Tournament Participant Statistics", styles["h1"]))
    story.append(Spacer(1, 12))

    story.append(Paragraph("Report Summary", styles["h2"]))
    summary_text = (
        f"&bull; Total tournaments processed (after date filter): {total_tournaments}<br/>"
        f"&bull; Zygarden tournaments with stats: {zygarden_count}<br/>"
        f"&bull; Dracoviz tournaments skipped: {dracoviz_count}<br/>"
        f"&bull; Other failed/skipped tournaments: {other_failed_count}"
    )
    story.append(Paragraph(summary_text, styles["Normal"]))
    story.append(Spacer(1, 12))

    story.append(Paragraph("Overall Statistics", styles["h2"]))
    story.append(Paragraph(f"Total unique users: {len(overall_stats)}", styles["Normal"]))
    story.append(Paragraph("Showing Top 20 participants by tournament count.", styles["Italic"]))
    story.append(Spacer(1, 12))

    # Overall stats table
    sorted_by_count = sorted(overall_stats.items(), key=lambda x: (-len(x[1]), x[0].lower()))
    overall_data = [["Username", "Tournament Count"]]
    for username, tournaments in sorted_by_count[:20]:  # Limit to top 20
        overall_data.append([username, len(tournaments)])

    table = Table(overall_data, colWidths=[300, 100])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 24))

    story.append(Paragraph("Per-Cup Statistics", styles["h2"]))
    sorted_cups = sorted(per_cup_stats.keys())
    for cup_name in sorted_cups:
        cup_stats = per_cup_stats[cup_name]
        cup_tournaments = {}
        for user_tournaments in cup_stats.values():
            cup_tournaments.update(user_tournaments)

        story.append(Paragraph(cup_name, styles["h3"]))
        story.append(Paragraph(f"Total tournaments for this cup: {len(cup_tournaments)}", styles["Normal"]))
        story.append(Paragraph(f"Total unique users in this cup: {len(cup_stats)}", styles["Normal"]))
        story.append(Spacer(1, 12))

        # Per-cup tournament list table
        story.append(Paragraph("Tournament List", styles["h4"]))
        cup_tournaments_data = [["Tournament Name", "Organizer"]]
        sorted_cup_tournaments = sorted(cup_tournaments.items(), key=lambda item: item[1].lower())
        for tournament_id, tournament_name in sorted_cup_tournaments:
            organizer = id_to_organizer_map.get(tournament_id, "N/A")
            link = f'<a href="https://zygarden.gg/tournaments/{tournament_id}">{tournament_name}</a>'
            cup_tournaments_data.append([Paragraph(link, styles["Normal"]), organizer])

        cup_tournaments_table = Table(cup_tournaments_data, colWidths=[300, 100])
        cup_tournaments_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(cup_tournaments_table)
        story.append(Spacer(1, 12))

        # Per-cup user stats table
        story.append(Paragraph("Top 20 Participants", styles["h4"]))
        cup_sorted_by_count = sorted(cup_stats.items(), key=lambda x: (-len(x[1]), x[0].lower()))
        cup_user_data = [["Username", "Tournament Count"]]
        for username, tournaments in cup_sorted_by_count[:20]:  # Limit to top 20
            cup_user_data.append([username, len(tournaments)])

        cup_user_table = Table(cup_user_data, colWidths=[300, 100])
        cup_user_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(cup_user_table)
        story.append(Spacer(1, 24))

    doc.build(story)
    logger.info(f"PDF report generated: {filename}")


def generate_html_report(
    overall_stats,
    per_cup_stats,
    total_tournaments,
    zygarden_count,
    dracoviz_count,
    other_failed_count,
    id_to_organizer_map,
):
    """Generates an HTML report from the aggregated stats and returns the HTML content."""

    def create_tournament_list_html(tournaments):
        if not tournaments:
            return "0"

        tournaments_html = f"<details><summary>{len(tournaments)}</summary><ul>"
        # Sort tournaments by name
        sorted_tournaments = sorted(tournaments.items(), key=lambda item: item[1].lower())
        for tournament_id, tournament_name in sorted_tournaments:
            organizer = id_to_organizer_map.get(tournament_id, "N/A")
            tournaments_html += (
                f'<li><a href="https://zygarden.gg/tournaments/{tournament_id}"'
                f"{tournament_name}</a> (Organizer: {organizer})</li>"
            )
        tournaments_html += "</ul></details>"
        return tournaments_html

    # --- CSS for styling ---
    html_style = """
    <style>
        body { font-family: sans-serif; margin: 2em; }
        h1, h2, h3, h4 { color: #333; }
        table { border-collapse: collapse; width: 100%; max-width: 800px; margin-bottom: 2em; }
        th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
        th { background-color: #f2f2f2; }
        details summary { cursor: pointer; }
        .container { display: flex; flex-wrap: wrap; gap: 2em; }
        .stats-section { flex: 1 1 45%; }
        .toc { list-style-type: none; padding-left: 0; }
        details ul { padding-left: 20px; }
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
        overall_html += f"<tr><td>{username}</td><td>{create_tournament_list_html(tournaments)}</td></tr>"
    overall_html += "</table></div>"

    overall_html += (
        "<div class='stats-section'><h3>Sorted by Tournament Count</h3>"
        "<table><tr><th>Username</th><th>Tournaments</th></tr>"
    )
    for username, tournaments in sorted_by_count:
        overall_html += f"<tr><td>{username}</td><td>{create_tournament_list_html(tournaments)}</td></tr>"
    overall_html += "</table></div>"

    overall_html += "</div></details>"

    # --- Per-Cup Stats Section ---
    per_cup_html = "<h2>Per-Cup Statistics</h2>"

    for cup_name in sorted_cups:
        cup_id = cup_name.replace(" ", "-")
        cup_stats = per_cup_stats[cup_name]

        # Collect all tournaments for the cup
        cup_tournaments = {}
        for user_tournaments in cup_stats.values():
            cup_tournaments.update(user_tournaments)
        total_cup_tournaments = len(cup_tournaments)

        per_cup_html += f"<details><summary><h3 id='{cup_id}'>{cup_name}</h3></summary>"
        per_cup_html += f"<p>Total tournaments for this cup: {total_cup_tournaments}</p>"
        per_cup_html += f"<p>Total unique users in this cup: {len(cup_stats)}</p>"

        # Create tournament list table for the cup
        cup_tournaments_html = "<details><summary><h4>Tournament List</h4></summary>"
        cup_tournaments_html += "<table><tr><th>Tournament Name</th><th>Organizer</th><th>Link</th></tr>"
        sorted_cup_tournaments = sorted(cup_tournaments.items(), key=lambda item: item[1].lower())
        for tournament_id, tournament_name in sorted_cup_tournaments:
            organizer = id_to_organizer_map.get(tournament_id, "N/A")
            cup_tournaments_html += f'<tr><td>{tournament_name}</td><td>{organizer}</td><td><a href="https://zygarden.gg/tournaments/{tournament_id}">Link</a></td></tr>'
        cup_tournaments_html += "</table></details>"

        per_cup_html += cup_tournaments_html

        per_cup_html += "<div class='container'>"

        cup_sorted_by_name = sorted(cup_stats.items(), key=lambda x: x[0].lower())
        cup_sorted_by_count = sorted(cup_stats.items(), key=lambda x: (-len(x[1]), x[0].lower()))

        per_cup_html += (
            "<div class='stats-section'><h4>Sorted by Username</h4>"
            "<table><tr><th>Username</th><th>Tournaments</th></tr>"
        )
        for username, tournaments in cup_sorted_by_name:
            per_cup_html += f"<tr><td>{username}</td><td>{create_tournament_list_html(tournaments)}</td></tr>"
        per_cup_html += "</table></div>"

        per_cup_html += (
            "<div class='stats-section'><h4>Sorted by Tournament Count</h4>"
            "<table><tr><th>Username</th><th>Tournaments</th></tr>"
        )
        for username, tournaments in cup_sorted_by_count:
            per_cup_html += f"<tr><td>{username}</td><td>{create_tournament_list_html(tournaments)}</td></tr>"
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

    return html_content


def main(csv_file_path: str, min_date_str: str, output_prefix: str):
    """
    Parses tournament data from a CSV, fetches details from the Zygarden API,
    and generates HTML and PDF reports.
    """
    try:
        min_date = datetime.strptime(min_date_str, "%Y-%m-%d")

        # 1. Parse and Filter Tournament List
        all_tournaments = parse_tournaments_csv(csv_file_path)
        logger.info(f"Successfully parsed {len(all_tournaments)} tournaments from CSV.")

        filtered_tournaments = filter_tournaments_by_date(all_tournaments, min_date)
        logger.info(
            f"Found {len(filtered_tournaments)} tournaments submitted on or after {min_date.strftime('%B %d, %Y')}."
        )

        id_to_organizer_map = {t.tournament_id: t.discord_username for t in filtered_tournaments}

        # 2. Fetch Details for Zygarden Tournaments
        logger.info("\n--- Fetching Zygarden Tournament Details ---")
        fetched_tournament_details = []
        skipped_dracoviz_count = 0
        failed_zygarden_count = 0

        for tournament in filtered_tournaments:
            if tournament.hosting_provider == HostingProvider.ZYGARDEN:
                try:
                    details = zygarden_api.get_tournament_details(tournament.tournament_id)
                    fetched_tournament_details.append(details)
                    logger.info(f"  Successfully fetched: {tournament.community} ({tournament.tournament_id})")
                except Exception as e:
                    failed_zygarden_count += 1
                    logger.error(
                        f"  Could not fetch details for {tournament.community} ({tournament.tournament_id}): {e}",
                    )

            elif tournament.hosting_provider == HostingProvider.DRACOVIZ:
                skipped_dracoviz_count += 1
                logger.warning(f"  Skipping Dracoviz tournament: {tournament.community} ({tournament.tournament_id})")

        # 3. Aggregate Statistics
        logger.info("\n--- Aggregating Statistics ---")
        overall_user_tournaments = defaultdict(dict)
        per_cup_user_tournaments = defaultdict(lambda: defaultdict(dict))

        for details in fetched_tournament_details:
            cup_name = details.meta.name
            for participant in details.participants:
                overall_user_tournaments[participant.name][details.id] = details.name
                per_cup_user_tournaments[cup_name][participant.name][details.id] = details.name

        logger.info("Aggregation complete.")

        # 4. Generate Reports
        html_report_filename = f"{output_prefix}.html"
        pdf_report_filename = f"{output_prefix}.pdf"

        html_content = generate_html_report(
            overall_user_tournaments,
            per_cup_user_tournaments,
            total_tournaments=len(filtered_tournaments),
            zygarden_count=len(fetched_tournament_details),
            dracoviz_count=skipped_dracoviz_count,
            other_failed_count=failed_zygarden_count,
            id_to_organizer_map=id_to_organizer_map,
        )

        with open(html_report_filename, "w", encoding="utf-8") as f:
            f.write(html_content)
        logger.info(f"\nHTML report generated: {html_report_filename}")

        generate_pdf_report(
            overall_user_tournaments,
            per_cup_user_tournaments,
            len(filtered_tournaments),
            len(fetched_tournament_details),
            skipped_dracoviz_count,
            failed_zygarden_count,
            id_to_organizer_map,
            pdf_report_filename,
        )

    except (ValueError, FileNotFoundError) as e:
        logger.error(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze tournament data from a CSV file.")
    parser.add_argument("csv_file", help="Path to the CSV file to analyze.")
    parser.add_argument(
        "--min-date",
        default="2025-09-23",
        help="The minimum submission date for tournaments (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--output-prefix",
        default="tournament_stats",
        help="Prefix for the output report files.",
    )
    args = parser.parse_args()
    main(args.csv_file, args.min_date, args.output_prefix)
