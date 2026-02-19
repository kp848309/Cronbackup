"""
BidsInfoGlobal CLI

This script provides a command-line interface to generate template Python scripts
for specific sections (Tender, Contract Awards, Project Info, and Grants) based on a URL input.
Each script is generated using predefined templates and saved in a directory named
after the URL's domain name.

Usage:
    Run the script in the command line with the following format:
    bidsinfoglobal genscript "https://www.example.com" --td --ca --pi --gr

Arguments:
    url : str
        The URL of the website to generate scripts for.
    --td : bool
        Generate a Tender script.
    --ca : bool
        Generate a Contract Awards script.
    --pi : bool
        Generate a Project Info script.
    --gr : bool
        Generate a Grants script.

Example:
    bidsinfoglobal generate "https://www.example.com" --td --ca --pi --gr
"""

import re
import argparse
from pathlib import Path
from urllib.parse import urlparse


def get_web_url_name(url):
    """
    Extracts a formatted name from the given URL to use as a directory name.

    This function removes common subdomains like 'www' and capitalizes each
    section of the domain. The result is formatted to remove any non-alphanumeric
    characters except underscores.

    Args:
        url (str): The URL of the website to format.

    Returns:
        str: A formatted name suitable for use as a directory name.
    """
    domain = urlparse(url).netloc
    parts = domain.split('.')[:-1]
    if parts[0] == 'www':
        parts.pop(0)

    formatted_name = '_'.join([part.capitalize() for part in parts[:2]])
    return re.sub(r'[^a-zA-Z0-9_]', '', formatted_name)


def generate_script(url, script_type):
    """
    Generates a Python script based on a template file for the specified section.

    This function reads a template file, replaces placeholders with the actual URL
    and formatted URL name, and writes the result to a new Python file in a directory
    named after the URL's domain.

    Args:
        url (str): The URL to include in the generated script.
        script_type (str): The type of script to generate (e.g., 'td', 'ca', 'pi', 'gr').

    Raises:
        FileNotFoundError: If the specified template file does not exist.
    """
    web_url_name = get_web_url_name(url)

    directory = Path(web_url_name)
    file_name = f"{script_type.upper()}_{web_url_name}.py"
    file_path = directory / file_name

    directory.mkdir(parents=True, exist_ok=True)

    template_file_path = Path(__file__).parent / 'templates' / f"{script_type}.txt"

    try:
        with open(template_file_path, 'r') as template_file:
            content = template_file.read()
    except FileNotFoundError:
        print(f"Template for '{script_type}' not found at {template_file_path}.")
        return

    content = content.replace('%%URL%%', url).replace('%%WEB_URL_NAME%%', web_url_name)

    file_path.write_text(content)
    print(f"Script '{file_path}' generated with URL: {url}")


def main():
    """
    Main entry point for the BidsInfoGlobal CLI.

    This function sets up the command-line argument parser, defines available commands,
    and handles the logic to generate scripts based on the provided arguments.

    Commands:
        genscript : Generate scripts for specified sections (Tender, Contract Awards, Project Info, Grants).
    """
    parser = argparse.ArgumentParser(description="BidsInfoGlobal CLI")
    subparsers = parser.add_subparsers(dest="command")

    generate_parser = subparsers.add_parser('genscript', help="Generate template scripts")
    generate_parser.add_argument('url', type=str, help="URL of the website to be scraped")
    generate_parser.add_argument('--td', action="store_true", help="Create Tender file")
    generate_parser.add_argument('--ca', action="store_true", help="Create Contract Awards file")
    generate_parser.add_argument('--pi', action="store_true", help="Create Project Info file")
    generate_parser.add_argument('--gr', action="store_true", help="Create Grants file")

    args = parser.parse_args()

    if args.command == 'genscript':
        if args.td:
            generate_script(args.url, 'td')
        if args.ca:
            generate_script(args.url, 'ca')
        if args.pi:
            generate_script(args.url, 'pi')
        if args.gr:
            generate_script(args.url, 'gr')
            
