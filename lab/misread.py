"""Make the client and its generated test agree on a wrong parameter name,
as they would if the API documentation had it wrong.

Usage: misread.py API_FILE OPTIONS_TYPE CASE_NAME OLD NEW
"""

import pathlib
import sys

api, options, case, old, new = sys.argv[1:]


def replace_after(path, marker, find, put):
    text = path.read_text()
    start = text.index(marker)
    at = text.index(find, start)
    path.write_text(text[:at] + put + text[at + len(find) :])


directory = pathlib.Path("sonarqube")
replace_after(directory / api, f"type {options} struct", f'url:"{old}"', f'url:"{new}"')
replace_after(directory / "api_cases_gen_test.go", f'name: "{case}"', f'"{old}": {{', f'"{new}": {{')
