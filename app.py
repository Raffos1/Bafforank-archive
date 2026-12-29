"""A small local web catalogue for the supplied Bradley–Terry rankings.

Run this file with Python and open http://127.0.0.1:8000.
"""
import ast
import csv
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse
from functools import lru_cache
import html
import json
import os
import re

FILE_NAME = "player_rankings 29 12 2026 FINE SEASON.txt"
REPORT_DIR = Path(__file__).with_name("player_reports_29-12-2026")
CHARACTER_MAP_FILE = Path(__file__).with_name("progetto modifica psd") / "region_logo_map.py"
CHARACTER_ICON_DIR = Path(__file__).with_name("characters")
REGION_ICON_DIR = Path(__file__).with_name("progetto modifica psd") / "regioni"
TOURNAMENT_ICON_DIR = Path(__file__).with_name("progetto modifica psd") / "icone"
STANDINGS_DIR = Path(__file__).with_name("progetto modifica psd") / "standings"
PROFILE_STANDINGS_ONLY_TOURNAMENTS = (
	"Cariddi Smash Reboot ReScarponi Di Babbo Natale",
	"Judikes Brawl XII",
)
PREVIOUS_RANKING_FILE = Path(__file__).with_name("progetto modifica psd") / "prev ranking.txt"
BRAND_LOGO_FILE = Path(__file__).with_name("bafforank-logo.png")
MAJOR_TOURNAMENTS = (
	("S", "Smash Masterclass 6"),
	("A+", "Ducato Binding Blade"),
	("A", "L'Arena Dei Pupi"),
	("A", "Red Carpet 2026"),
)
TOURNAMENT_WEIGHT_TIERS = {
	2.5: "S",
	2.2: "A+",
	2.0: "A",
	1.7: "B+",
	1.5: "B",
	1.0: "C",
	0.75: "D",
}
PORT = int(os.environ.get("PORT", 8000))
uploaded_text = None

COUNTRY_ALIASES = {
	"CHL": "CL",
	"GER": "DE",
	"SLV": "SV",
	"UK": "GB",
	"USA": "US",
}

COUNTRY_FLAG_SVGS = {
	"AT": '<rect width="30" height="20" fill="#ed2939"/><rect y="6.67" width="30" height="6.66" fill="#fff"/>',
	"BE": '<rect width="10" height="20" fill="#111"/><rect x="10" width="10" height="20" fill="#fae042"/><rect x="20" width="10" height="20" fill="#ed2939"/>',
	"BR": '<rect width="30" height="20" fill="#009b3a"/><path d="M15 2 28 10 15 18 2 10Z" fill="#ffdf00"/><circle cx="15" cy="10" r="4.3" fill="#002776"/>',
	"CL": '<rect width="30" height="10" fill="#fff"/><rect y="10" width="30" height="10" fill="#d52b1e"/><rect width="10" height="10" fill="#0039a6"/><path d="m5 1.8 1.1 2.25 2.48.36-1.79 1.75.42 2.47L5 7.47l-2.22 1.16.42-2.47L1.41 4.41l2.48-.36Z" fill="#fff"/>',
	"DE": '<rect width="30" height="6.67" fill="#111"/><rect y="6.67" width="30" height="6.66" fill="#d00"/><rect y="13.33" width="30" height="6.67" fill="#ffce00"/>',
	"ES": '<rect width="30" height="20" fill="#aa151b"/><rect y="5" width="30" height="10" fill="#f1bf00"/>',
	"FI": '<rect width="30" height="20" fill="#fff"/><path d="M8 0h4v20H8zM0 8h30v4H0z" fill="#003580"/>',
	"FR": '<rect width="10" height="20" fill="#002395"/><rect x="10" width="10" height="20" fill="#fff"/><rect x="20" width="10" height="20" fill="#ed2939"/>',
	"GB": '<rect width="30" height="20" fill="#012169"/><path d="m0 0 30 20M30 0 0 20" stroke="#fff" stroke-width="5"/><path d="m0 0 30 20M30 0 0 20" stroke="#c8102e" stroke-width="2"/><path d="M12 0h6v20h-6zM0 7h30v6H0z" fill="#fff"/><path d="M13.5 0h3v20h-3zM0 8.5h30v3H0z" fill="#c8102e"/>',
	"GR": '<rect width="30" height="20" fill="#0d5eaf"/><path d="M0 2.22h30v2.22H0zM0 6.67h30v2.22H0zM0 11.11h30v2.22H0zM0 15.56h30v2.22H0z" fill="#fff"/><path d="M0 0h11.11v11.11H0z" fill="#fff"/><path d="M4.44 0h2.22v11.11H4.44zM0 4.44h11.11v2.22H0z" fill="#0d5eaf"/>',
	"HN": '<rect width="30" height="20" fill="#0073cf"/><rect y="6.67" width="30" height="6.66" fill="#fff"/><g fill="#0073cf"><circle cx="9" cy="8.5" r=".75"/><circle cx="15" cy="8.5" r=".75"/><circle cx="21" cy="8.5" r=".75"/><circle cx="12" cy="11.5" r=".75"/><circle cx="18" cy="11.5" r=".75"/></g>',
	"NL": '<rect width="30" height="6.67" fill="#ae1c28"/><rect y="6.67" width="30" height="6.66" fill="#fff"/><rect y="13.33" width="30" height="6.67" fill="#21468b"/>',
	"SV": '<rect width="30" height="6.67" fill="#0047ab"/><rect y="6.67" width="30" height="6.66" fill="#fff"/><rect y="13.33" width="30" height="6.67" fill="#0047ab"/>',
	"US": '<rect width="30" height="20" fill="#b22234"/><path d="M0 1.54h30v1.54H0zM0 4.62h30v1.54H0zM0 7.69h30v1.54H0zM0 10.77h30v1.54H0zM0 13.85h30v1.54H0zM0 16.92h30v1.54H0z" fill="#fff"/><rect width="13" height="10.77" fill="#3c3b6e"/><g fill="#fff"><circle cx="2.5" cy="2.2" r=".55"/><circle cx="5.5" cy="2.2" r=".55"/><circle cx="8.5" cy="2.2" r=".55"/><circle cx="11.5" cy="2.2" r=".55"/><circle cx="4" cy="4.8" r=".55"/><circle cx="7" cy="4.8" r=".55"/><circle cx="10" cy="4.8" r=".55"/><circle cx="2.5" cy="7.4" r=".55"/><circle cx="5.5" cy="7.4" r=".55"/><circle cx="8.5" cy="7.4" r=".55"/><circle cx="11.5" cy="7.4" r=".55"/></g>',
}


def load_map_assignment(variable_name):
	tree = ast.parse(CHARACTER_MAP_FILE.read_text(encoding="utf-8-sig"), filename=str(CHARACTER_MAP_FILE))
	for node in tree.body:
		if isinstance(node, ast.Assign) and any(
			isinstance(target, ast.Name) and target.id == variable_name
			for target in node.targets
		):
			return ast.literal_eval(node.value)
	raise ValueError(f"{variable_name} not found in {CHARACTER_MAP_FILE}")


def load_character_map():
	return load_map_assignment("REGION_LOGO_MAP")


def load_community_include_map():
	return load_map_assignment("COMMUNITY_INCLUDE_MAP")


def player_key(name):
	name = re.sub(r"\s+\([a-z]{2,3}\)$", "", name.casefold(), flags=re.IGNORECASE)
	return re.sub(r"\s+", " ", name).strip()


def player_name_and_country(name):
	match = re.search(r"\s+\(([A-Z]{2,3})\)\s*$", name, re.IGNORECASE)
	if not match:
		return name, "", ""
	country_code = COUNTRY_ALIASES.get(match.group(1).upper(), match.group(1).upper())
	flag = "".join(chr(0x1F1E6 + ord(char) - ord("A")) for char in country_code) if len(country_code) == 2 and country_code.isalpha() else ""
	return name[:match.start()].rstrip(), country_code, flag


def country_flag_svg(country_code):
	content = COUNTRY_FLAG_SVGS.get(country_code)
	if content is None:
		return None
	return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 20">{content}</svg>'


def country_flag_markup(country_code, class_name, fallback="", fallback_class_name=None):
	if country_code in COUNTRY_FLAG_SVGS:
		return (
			f'<img class="{class_name}" src="/flags/{country_code}.svg" '
			f'alt="{country_code} flag" title="{country_code}" loading="lazy">'
		)
	if fallback:
		fallback_class_name = fallback_class_name or class_name
		return f'<span class="{fallback_class_name}" title="{country_code}">{html.escape(fallback)}</span>'
	return ""


CHARACTER_MAP = load_character_map()
COMMUNITY_INCLUDE_MAP = load_community_include_map()
CHARACTER_MAP_BY_PLAYER = {player_key(name): data for name, data in CHARACTER_MAP.items()}
CHARACTER_MAP_NAME_BY_PLAYER = {player_key(name): name for name in CHARACTER_MAP}
CHARACTER_ICON_ALIASES = {
	"Mii Brawler.png": "ZZ.png",
	"Mii Gunner.png": "ZZZ.png",
	"Mii Swordfighter.png": "ZZZZ.png",
}
REGION_ICON_ALIASES = {"sig_lei.png": "sig lei.png"}


def tournament_title(name):
	return re.sub(r"\s*\.(?:csv|txt|png)$", "", name.strip(), flags=re.IGNORECASE).strip()


def tournament_key(name):
	name = tournament_title(name).replace("’", "'").replace("‘", "'")
	return re.sub(r"\s+", " ", name).casefold()


def roman_numeral_value(value):
	values = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}
	total = previous = 0
	for character in reversed(value.casefold()):
		current = values[character]
		if current < previous:
			total -= current
		else:
			total += current
		previous = current
	return total


def tournament_edition_value(value):
	return int(value) if value.isdigit() else roman_numeral_value(value)


TOURNAMENT_ICON_FILES = {}
if TOURNAMENT_ICON_DIR.is_dir():
	for icon_path in sorted(TOURNAMENT_ICON_DIR.glob("*.png"), key=lambda path: path.name.casefold()):
		TOURNAMENT_ICON_FILES.setdefault(tournament_key(icon_path.name), icon_path.name)

TOURNAMENT_ICON_SERIES = (
	re.compile(r"judikes brawl\s+([ivxlcdm]+)"),
	re.compile(r"puglia fgc\s*-?\s*round\s+(\d+)"),
	re.compile(r"strasmash\s*#?\s*(\d+)"),
	re.compile(r"victory road\s+(\d+)"),
	re.compile(r"milano smash district\s*-\s*([ivxlcdm]+)"),
	re.compile(r"winds of piracy\s+(\d+)"),
	re.compile(r"next level\s*-\s*chapter\s+(\d+)"),
	re.compile(r"dehscension\s+([ivxlcdm]+)"),
	re.compile(r"dehtour\s+([ivxlcdm]+|\d+)"),
	re.compile(r"path to glory\s+(\d+)"),
	re.compile(r"toucan's fight club\s+(\d+)(?:\s*-\s*\d+)?"),
	re.compile(r"super smash brothers club\s+(\d+)(?:st|nd|rd|th)\s+edition"),
)


def tournament_icon_for(name):
	key = tournament_key(name)
	if key in TOURNAMENT_ICON_FILES:
		return TOURNAMENT_ICON_FILES[key]
	for series_pattern in TOURNAMENT_ICON_SERIES:
		requested = series_pattern.fullmatch(key)
		if not requested:
			continue
		requested_edition = tournament_edition_value(requested.group(1))
		previous_editions = []
		for icon_key, icon_name in TOURNAMENT_ICON_FILES.items():
			candidate = series_pattern.fullmatch(icon_key)
			if not candidate:
				continue
			edition = tournament_edition_value(candidate.group(1))
			if edition == requested_edition:
				return icon_name
			if edition < requested_edition:
				previous_editions.append((edition, icon_name))
		if previous_editions:
			return max(previous_editions)[1]
	return None


STANDING_NAME_ALIAS_GROUPS = (
	("AeroPancake", "Giovanni Muciaccia", "UNCosauro", "JOHN SBITTCG"),
	("DAIQUIRI<3", "Ghendai"),
	("Cacca Dura", "Katai Unko", "硬いうんこ Katai Unko", "硬いうんこ"),
	("StillEx", "Ex_IlLeone", "Ex_Castagnaro"),
	("Phantom_D", "怪盗Ｄ"),
	("Roxie", "Drapion"),
	("geno2205", "genyo"),
	("Trav", "Charlie Kirk"),
	("Serra", "Gorgonserra"),
	("Cadlyy", "4AVARELLO", "Pane Carasau", "LA BUBINA REVENGE 2"),
	("Sparkyy", "| Sparkyy"),
	("AlanFir3", "| AlanFir3"),
	("ArrobAbgius", "ArrobAbgus"),
	("MVarmata", "Nutty Professor", "Armata di Allah"),
	("Mattyus", "Carlo Conti"),
	("wally raccooon", "Carlo Conti"),
	("Valerio", "wally raccooon"),
	("Mettyu", "xMettyu"),
	("Rekiroth", "Reki"),
	("Totem", "pentol"),
	("Skydago", "Bad Dreams"),
	("Tamenko", "Diddyblud"),
	("LionelBell", "Lionel Bell"),
	("Jigglypoly", "Poly"),
	("Naive", "CloudGigaPoppe"),
	("DaSquid", "Mia Nonna", "Lievito Padre"),
	("Raffaele", "Dilemma", "R4E", "LABEL"),
	("DunkMaster", "Totem"),
	("Extrick", "Extrick the Planter"),
)
STANDING_NAME_ALIAS_KEYS = {}
for alias_group in STANDING_NAME_ALIAS_GROUPS:
	alias_keys = tuple(dict.fromkeys(player_key(alias) for alias in alias_group))
	for alias_key in alias_keys:
		STANDING_NAME_ALIAS_KEYS[alias_key] = alias_keys


def standing_name_keys(name):
	candidates = [name.strip()]
	team_parts = re.split(r"\s+[|_]\s+", name.strip())
	if len(team_parts) > 1:
		candidates.append(team_parts[-1].strip())
	keys = []
	for candidate in candidates:
		variants = [candidate]
		try:
			decoded = candidate.encode("latin-1").decode("utf-8")
			if decoded != candidate:
				variants.append(decoded)
		except (UnicodeEncodeError, UnicodeDecodeError):
			pass
		for variant in variants:
			key = player_key(variant)
			if key and key not in keys:
				keys.append(key)
	for key in tuple(keys):
		for alias_key in STANDING_NAME_ALIAS_KEYS.get(key, ()):
			if alias_key not in keys:
				keys.append(alias_key)
	return keys


PREVIOUS_RANKING_ALIAS_GROUPS = (
	("Oshawott2206", "Oshwott2206"),
	("Vingé", "Vingè"),
)
PREVIOUS_RANKING_ALIAS_KEYS = {}
for alias_group in PREVIOUS_RANKING_ALIAS_GROUPS:
	alias_keys = tuple(dict.fromkeys(player_key(alias) for alias in alias_group))
	for alias_key in alias_keys:
		PREVIOUS_RANKING_ALIAS_KEYS[alias_key] = alias_keys


def previous_ranking_name_keys(name):
	keys = standing_name_keys(name)
	for key in tuple(keys):
		for alias_key in PREVIOUS_RANKING_ALIAS_KEYS.get(key, ()):
			if alias_key not in keys:
				keys.append(alias_key)
	return keys


@lru_cache(maxsize=1)
def load_previous_rankings():
	rankings = {}
	period = None
	order = 0
	for line in PREVIOUS_RANKING_FILE.read_text(encoding="utf-8-sig").splitlines():
		line = line.strip()
		if not line:
			continue
		period_match = re.match(r"^Periodo:\s*(.+)$", line, re.IGNORECASE)
		if period_match:
			period = period_match.group(1).strip()
			continue
		if not period:
			continue
		honorable_match = re.match(r"^(?:Honorable mentions|HM):\s*(.*)$", line, re.IGNORECASE)
		if honorable_match:
			entries = (
				("HM", name.strip())
				for name in re.split(r",\s*", honorable_match.group(1))
				if name.strip()
			)
		else:
			placing, separator, name = line.partition("|")
			if not separator or not placing.strip().isdigit() or not name.strip():
				continue
			entries = ((placing.strip(), name.strip()),)
		for place, name in entries:
			record = {
				"period": period,
				"place": place,
				"name": name,
				"order": order,
			}
			order += 1
			for key in previous_ranking_name_keys(name):
				rankings.setdefault(key, []).append(record)
	return rankings


def previous_rankings_for_player(name):
	matches = {}
	rankings = load_previous_rankings()
	for key in previous_ranking_name_keys(name):
		for entry in rankings.get(key, ()):
			matches[entry["order"]] = entry
	return sorted(matches.values(), key=lambda entry: entry["order"])


def load_standings_file(path):
	with path.open(encoding="utf-8-sig", newline="") as file:
		rows = list(csv.reader(file))
	if not rows:
		return []

	fieldnames = {field.strip() for field in rows[0]}
	required_columns = {"Rank", "Player", "Matches"}
	if not required_columns.issubset(fieldnames):
		matrix_names = [name.strip() for name in rows[0][1:]]
		matrix_rows = rows[1:]
		if not rows[0] or rows[0][0].strip() or not all(matrix_names):
			raise ValueError(f"Missing Rank, Player, or Matches columns in {path}")
		if len(set(matrix_names)) != len(matrix_names):
			raise ValueError(f"Duplicate player names in standings matrix {path}")
		if len(matrix_rows) != len(matrix_names):
			raise ValueError(f"Player row count does not match standings matrix header in {path}")

		entries = []
		for rank, (player_name, row) in enumerate(zip(matrix_names, matrix_rows), start=1):
			if not row or row[0].strip() != player_name:
				raise ValueError(f"Player row order does not match standings matrix header in {path}")
			if len(row) != len(matrix_names) + 1:
				raise ValueError(f"Invalid standings matrix row width in {path}")
			matches_played = 0
			for opponent_index, result in enumerate(row[1:]):
				if opponent_index == rank - 1:
					continue
				match = re.fullmatch(r"\s*(\d+)\s*--\s*(\d+)\s*", result)
				if not match:
					raise ValueError(f"Invalid match result {result!r} in {path}")
				if int(match.group(1)) + int(match.group(2)) > 0:
					matches_played += 1
			entries.append({
				"name": player_name,
				"rank": rank,
				"matches": matches_played,
				"keys": standing_name_keys(player_name),
			})
		# Matrix exports keep players in placement order across their header and row labels.
		return entries

	with path.open(encoding="utf-8-sig", newline="") as file:
		reader = csv.DictReader(file)
		entries = []
		for row in reader:
			player_name = (row.get("Player") or "").strip()
			rank_text = (row.get("Rank") or "").strip()
			matches_text = (row.get("Matches") or "").strip()
			if not player_name and not rank_text and not matches_text:
				continue
			try:
				rank = int(rank_text)
			except ValueError as error:
				raise ValueError(f"Invalid rank {rank_text!r} in {path}") from error
			try:
				matches_played = int(matches_text)
			except ValueError as error:
				raise ValueError(f"Invalid match count {matches_text!r} in {path}") from error
			if matches_played < 0:
				raise ValueError(f"Negative match count {matches_played} in {path}")
			if matches_played == 0:
				continue
			entries.append({
				"name": player_name,
				"rank": rank,
				"matches": matches_played,
				"keys": standing_name_keys(player_name),
			})
	return entries


@lru_cache(maxsize=1)
def load_tournament_standings():
	standings = {}
	for path in sorted(STANDINGS_DIR.glob("*.csv"), key=lambda item: item.name.casefold()):
		key = tournament_key(path.stem)
		if key in standings:
			raise ValueError(f"Duplicate tournament standings for {path.stem}")
		standings[key] = {"name": path.stem, "entries": load_standings_file(path)}
	return standings


@lru_cache(maxsize=1)
def load_major_standings():
	all_standings = load_tournament_standings()
	standings = {}
	for tier, tournament_name in MAJOR_TOURNAMENTS:
		key = tournament_key(tournament_name)
		if key not in all_standings:
			raise FileNotFoundError(STANDINGS_DIR / f"{tournament_name}.csv")
		standings[tournament_name] = {
			"tier": tier,
			"entries": all_standings[key]["entries"],
		}
	return standings


def standing_for_player(entries, player_name):
	for key in standing_name_keys(player_name):
		matches = [entry for entry in entries if key in entry["keys"]]
		if not matches:
			continue
		if len({entry["rank"] for entry in matches}) == 1:
			return matches[0]
		return None
	return None


def ordinal_place(rank):
	if 10 <= rank % 100 <= 13:
		suffix = "th"
	else:
		suffix = {1: "st", 2: "nd", 3: "rd"}.get(rank % 10, "th")
	return f"{rank}{suffix}"


def placing_css_class(rank):
	return {
		1: "placing-gold",
		2: "placing-silver",
		3: "placing-bronze",
	}.get(rank, "")


def tournament_detail_href(tournament_name, player_name=None):
	if tournament_key(tournament_name) not in load_tournament_standings():
		return None
	query = f"name={quote(tournament_name, safe='')}"
	if player_name:
		query += f"&player={quote(player_name, safe='')}"
	return f"/tournament?{query}"


def major_results_html(player_name):
	standings = load_major_standings()
	cards = []
	for tier, tournament_name in MAJOR_TOURNAMENTS:
		result = standing_for_player(standings[tournament_name]["entries"], player_name)
		icon_name = tournament_icon_for(tournament_name)
		icon_html = (
			f'<img class="major-icon" src="/tournament-icons/{quote(icon_name, safe="")}" '
			f'alt="{html.escape(tournament_name, quote=True)}" loading="lazy">'
			if icon_name else ""
		)
		place = ordinal_place(result["rank"]) if result else "—"
		place_class = placing_css_class(result["rank"]) if result else ""
		tournament_href = tournament_detail_href(tournament_name, player_name)
		tournament_name_html = html.escape(tournament_name)
		if tournament_href:
			tournament_href = html.escape(tournament_href, quote=True)
			tournament_name_html = (
				f'<a class="tournament-link" href="{tournament_href}">'
				f'{tournament_name_html}</a>'
			)
		cards.append(
			f'<article class="major-result-card"><div class="major-logo">{icon_html}'
			f'<span class="major-tier">{tier}</span></div>'
			f'<div class="major-event-name">{tournament_name_html}</div>'
			f'<div class="major-place {place_class}">{place}</div></article>'
		)
	return "".join(cards)


MISSING_CHARACTER_ICONS = sorted({
	CHARACTER_ICON_ALIASES.get(entry["personaggio"], entry["personaggio"])
	for entry in CHARACTER_MAP.values()
	if entry.get("personaggio")
	and entry["personaggio"].casefold() != "vuoto.png"
	and not (CHARACTER_ICON_DIR / CHARACTER_ICON_ALIASES.get(entry["personaggio"], entry["personaggio"])).is_file()
})
MISSING_REGION_LOGOS = sorted({
	REGION_ICON_ALIASES.get(entry["regione"], entry["regione"])
	for entry in CHARACTER_MAP.values()
	if entry.get("regione")
	and not (REGION_ICON_DIR / REGION_ICON_ALIASES.get(entry["regione"], entry["regione"])).is_file()
})


def character_for_player(name):
	entry = CHARACTER_MAP_BY_PLAYER.get(player_key(name))
	if not entry:
		return None
	icon_name = CHARACTER_ICON_ALIASES.get(entry.get("personaggio", ""), entry.get("personaggio", ""))
	if not icon_name or icon_name.casefold() == "vuoto.png" or Path(icon_name).name != icon_name:
		return None
	if not (CHARACTER_ICON_DIR / icon_name).is_file():
		return None
	return icon_name


def character_group_for_player(name):
	entry = CHARACTER_MAP_BY_PLAYER.get(player_key(name))
	if not entry:
		return None
	character_name = entry.get("personaggio", "")
	if not character_name or character_name.casefold() == "vuoto.png":
		return None
	group = re.sub(r"\s+\d+$", "", Path(character_name).stem).strip()
	return group or None


def region_for_player(name):
	entry = CHARACTER_MAP_BY_PLAYER.get(player_key(name))
	if not entry or not entry.get("regione"):
		return None
	region_file = entry["regione"]
	if Path(region_file).name != region_file:
		return None
	icon_name = REGION_ICON_ALIASES.get(region_file, region_file)
	if Path(icon_name).name != icon_name or Path(icon_name).suffix.casefold() != ".png":
		return None
	if not (REGION_ICON_DIR / icon_name).is_file():
		return None
	return icon_name


def opponent_icon_markup(name):
	icons = []
	region_icon = region_for_player(name)
	if region_icon:
		region_label = html.escape(Path(region_icon).stem.replace("_", " ").title())
		icons.append(
			f'<img class="opponent-region-icon" src="/region-icons/{quote(region_icon, safe="")}" '
			f'alt="{region_label}" title="Regione: {region_label}" loading="lazy">'
		)
	character_icon = character_for_player(name)
	if character_icon:
		character_label = html.escape(Path(character_icon).stem)
		icons.append(
			f'<img class="opponent-character-icon" src="/icons/{quote(character_icon, safe="")}" '
			f'alt="{character_label}" title="Personaggio: {character_label}" loading="lazy">'
		)
	if not icons:
		return ""
	return f'<span class="opponent-icons" aria-hidden="true">{"".join(icons)}</span>'


def tournament_player_markup(name, report_keys):
	display_name = re.split(r"\s+[|_]\s+", name.strip())[-1].strip()
	lookup_name = next(
		(
			CHARACTER_MAP_NAME_BY_PLAYER[key]
			for key in standing_name_keys(name)
			if key in CHARACTER_MAP_NAME_BY_PLAYER
		),
		display_name,
	)
	player_name, country_code, flag = player_name_and_country(display_name)
	if not country_code:
		report_path = find_player_report(display_name)
		if report_path:
			_, country_code, flag = player_name_and_country(report_path.stem)
	flag_html = country_flag_markup(
		country_code,
		"country-flag",
		flag,
		fallback_class_name="country-flag-fallback",
	)
	content = (
		f'<span class="tournament-player">{opponent_icon_markup(lookup_name)}{flag_html}'
		f'<span class="opponent">{html.escape(player_name)}</span></span>'
	)
	if report_name_key(player_name) not in report_keys:
		return content
	href = html.escape(f"/player?name={quote(player_name, safe='')}", quote=True)
	return f'<a class="opponent-link" href="{href}">{content}</a>'


def displayed_rating(ability, manual):
	try:
		if float(manual) != float(ability):
			return manual, "Manual"
	except ValueError:
		pass
	return ability, "Ability"


def parse_data(text):
	players = []
	section = "rankings"
	for line in text.splitlines():
		line = line.strip()
		if "--- INVADERS" in line:
			section = "invaders"
			continue
		if section == "rankings" and "--- MID-TIER QUALIFIED" in line:
			section = "skip"
			continue
		if not line or " | " not in line or line.startswith("Rank |"):
			continue
		if section == "skip":
			continue
		fields = [part.strip() for part in line.split(" | ")]
		match = re.match(r"^(\d+(?:\.\d+)?)\.\s*(.*)$", fields[0])
		if not match:
			continue
		expected = 17 if section == "rankings" else 14
		if len(fields) > expected:
			extra = len(fields) - expected
			try:
				float(fields[1])
				name_has_pipe = False
			except ValueError:
				name_has_pipe = True
			if name_has_pipe:
				fields = [" | ".join(fields[:extra + 1]), *fields[extra + 1:]]
			else:
				highlights_index = expected - 2
				fields = [
					*fields[:highlights_index],
					" | ".join(fields[highlights_index:-1]),
					fields[-1],
				]
			match = re.match(r"^(\d+(?:\.\d+)?)\.\s*(.*)$", fields[0])
		try:
			rank = float(match.group(1))
			name = match.group(2)
			raw_name = name
			name, country_code, flag = player_name_and_country(name)
			if not country_code:
				name = raw_name
			if section == "rankings":
				if len(fields) < 17:
					continue
				ability, manual, multiplier = fields[1:4]
				tournaments, tiers = fields[4], fields[5:10]
				sets, opponents, winrate = fields[10:13]
				top20, top50, highlights, rival = fields[13:17]
			else:
				if len(fields) < 14:
					continue
				ability, manual = fields[1:3]
				multiplier, tournaments, tiers = "—", fields[3], fields[4:9]
				sets, opponents, winrate = fields[9:12]
				top20, top50 = "—", "—"
				highlights, rival = fields[12:14]
			rating, rating_source = displayed_rating(ability, manual)
			players.append({
				"rank": rank, "source_order": len(players), "name": name, "country_code": country_code,
				"flag": flag, "country_flag_svg": country_code in COUNTRY_FLAG_SVGS,
				"character_icon": character_for_player(name),
				"character_group": character_group_for_player(name),
				"region_icon": region_for_player(name),
				"ability": ability, "rating": rating, "rating_source": rating_source,
				"manual": manual, "multiplier": multiplier,
				"tournaments": tournaments, "tiers": tiers, "sets": sets,
				"opponents": opponents, "winrate": winrate,
				"top20": top20, "top50": top50, "highlights": highlights,
				"rival": rival.replace("Rival: ", "", 1), "type": section,
			})
		except (ValueError, IndexError):
			continue
	return players


def report_name_key(name):
	name = re.sub(r'[<>:"/\\|?*]', "_", name)
	name = re.sub(r"\s+", " ", name).strip().casefold()
	return re.sub(r"\s+\([a-z]{2,3}\)$", "", name, flags=re.IGNORECASE)


def find_player_report(name):
	key = report_name_key(name)
	return next((path for path in REPORT_DIR.glob("*.txt") if report_name_key(path.stem) == key), None)


def opponent_link_markup(name, report_keys):
	display_name, country_code, flag = player_name_and_country(name)
	flag_html = country_flag_markup(
		country_code,
		"country-flag",
		flag,
		fallback_class_name="country-flag-fallback",
	)
	content = (
		f'{opponent_icon_markup(display_name)}{flag_html}'
		f'<span class="opponent">{html.escape(display_name)}</span>'
	)
	if report_name_key(display_name) not in report_keys:
		return content
	href = html.escape(f"/player?name={quote(display_name, safe='')}", quote=True)
	return f'<a class="opponent-link" href="{href}">{content}</a>'


def load_ranking_snapshots():
	snapshots = []
	for path in Path(__file__).parent.glob("player_rankings *.txt"):
		match = re.fullmatch(r"player_rankings (\d{2} \d{2} \d{4})(?: (.+))?", path.stem)
		if not match:
			continue
		ranking_date = datetime.strptime(match.group(1), "%d %m %Y").date()
		date_label = ranking_date.strftime("%d/%m/%Y")
		if match.group(2):
			date_label = f"{date_label} - {match.group(2)}"
		players = parse_data(path.read_text(encoding="utf-8-sig"))
		for player in players:
			player["comparison_keys"] = previous_ranking_name_keys(player["name"])
		snapshots.append({
			"date": ranking_date.isoformat(),
			"date_label": date_label,
			"source": path.name,
			"players": players,
		})
	snapshots.sort(key=lambda snapshot: snapshot["date"])
	if snapshots and snapshots[-1]["source"] == FILE_NAME:
		all_standings = load_tournament_standings()
		new_standings = []
		for tournament_name in PROFILE_STANDINGS_ONLY_TOURNAMENTS:
			event = all_standings.get(tournament_key(tournament_name))
			if event is None:
				raise FileNotFoundError(STANDINGS_DIR / f"{tournament_name}.csv")
			new_standings.append(event["entries"])
		for player in snapshots[-1]["players"]:
			report_path = find_player_report(player["name"])
			report_tournaments = (
				parse_tournament_summary(report_path.read_text(encoding="utf-8-sig"))
				if report_path else []
			)
			reported_keys = {
				tournament_key(tournament["name"])
				for tournament in report_tournaments
			}
			additional_tournaments = sum(
				tournament_key(tournament_name) not in reported_keys
				and standing_for_player(entries, player["name"]) is not None
				for tournament_name, entries in zip(
					PROFILE_STANDINGS_ONLY_TOURNAMENTS,
					new_standings,
				)
			)
			expected_tournaments = len(report_tournaments) + additional_tournaments
			tournament_count = re.fullmatch(r"(\d+)(\*)?", player["tournaments"])
			if tournament_count is None:
				raise ValueError(f"Invalid tournament count for {player['name']!r}")
			if expected_tournaments > int(tournament_count.group(1)):
				player["tournaments"] = (
					f"{expected_tournaments}{tournament_count.group(2) or ''}"
				)
	return snapshots


def parse_tournament_summary(report_text):
	row_pattern = re.compile(
		r"^\s+- (.+):\s+(\d+)-(\d+) \(w=([-+]?\d+(?:\.\d+)?)-([-+]?\d+(?:\.\d+)?)\) "
		r"\| Abs ≈\s*([-+]?\d+(?:\.\d+)?) \| Signed ≈\s*([-+]?\d+(?:\.\d+)?)$"
	)
	tournaments = []
	in_summary = False
	for line in report_text.splitlines():
		if line.strip() == "Tournament summary (by absolute impact):":
			in_summary = True
			continue
		if not in_summary:
			continue
		if line.startswith("Total sets across tournaments:"):
			break
		if not line.strip():
			continue
		match = row_pattern.match(line)
		if not match:
			if line.lstrip().startswith("- "):
				raise ValueError(f"Unrecognized tournament summary row: {line}")
			continue
		tournaments.append({
			"name": match.group(1).strip(),
			"record": f"{match.group(2)}-{match.group(3)}",
			"weighted_wins": float(match.group(4)),
			"weighted_losses": float(match.group(5)),
			"absolute_impact": float(match.group(6)),
			"signed_impact": float(match.group(7)),
		})
	return tournaments


def tournament_rows_html(tournaments, player_name):
	rows = []
	all_standings = load_tournament_standings()
	major_tiers = {
		tournament_key(name): tier
		for tier, name in MAJOR_TOURNAMENTS
	}
	for tournament in tournaments:
		event_standings = all_standings.get(tournament_key(tournament["name"]))
		placing_result = (
			standing_for_player(event_standings["entries"], player_name)
			if event_standings else None
		)
		placing = ordinal_place(placing_result["rank"]) if placing_result else "—"
		placing_class = placing_css_class(placing_result["rank"]) if placing_result else ""
		wins, losses = (int(value) for value in tournament["record"].split("-"))
		total_sets = wins + losses
		major_tier = major_tiers.get(tournament_key(tournament["name"]))
		if major_tier:
			tier = major_tier
		elif not total_sets:
			tier = "—"
		else:
			set_weight = round(
				(tournament["weighted_wins"] + tournament["weighted_losses"]) / total_sets,
				2,
			)
			closest_weight = min(TOURNAMENT_WEIGHT_TIERS, key=lambda weight: abs(weight - set_weight))
			tier = TOURNAMENT_WEIGHT_TIERS[closest_weight]
		icon_name = tournament_icon_for(tournament["name"])
		icon_html = (
			f'<img class="tournament-row-icon" src="/tournament-icons/{quote(icon_name, safe="")}" '
			f'alt="" loading="lazy">'
			if icon_name else ""
		)
		signed_impact = tournament["signed_impact"]
		impact_class = "impact-win" if signed_impact > 0 else "impact-loss" if signed_impact < 0 else "impact-neutral"
		tournament_href = tournament_detail_href(tournament["name"], player_name)
		tournament_name_html = html.escape(tournament["name"])
		if tournament_href:
			tournament_href = html.escape(tournament_href, quote=True)
			tournament_name_html = (
				f'<a class="tournament-link" href="{tournament_href}">'
				f'{icon_html}<span>{tournament_name_html}</span></a>'
			)
		else:
			tournament_name_html = f'{icon_html}<span>{tournament_name_html}</span>'
		rows.append(
			"<tr>"
			f'<td class="tournament-name-cell">{tournament_name_html}</td>'
			f'<td>{tournament["record"]}</td>'
			f'<td>{tier}</td>'
			f'<td class="{placing_class}">{placing}</td>'
			f'<td class="{impact_class}">{signed_impact:+.3f}</td>'
			f'<td>{tournament["absolute_impact"]:.3f}</td>'
			"</tr>"
		)
	return "".join(rows) or '<tr><td colspan="6" class="muted">Nessun torneo registrato.</td></tr>'


def standings_only_tournaments_html(player_name, report_tournaments):
	all_standings = load_tournament_standings()
	reported_keys = {tournament_key(tournament["name"]) for tournament in report_tournaments}
	rows = []
	for tournament_name in PROFILE_STANDINGS_ONLY_TOURNAMENTS:
		key = tournament_key(tournament_name)
		if key in reported_keys:
			continue
		event = all_standings.get(key)
		if event is None:
			raise FileNotFoundError(STANDINGS_DIR / f"{tournament_name}.csv")
		placing_result = standing_for_player(event["entries"], player_name)
		if placing_result is None:
			continue
		icon_name = tournament_icon_for(tournament_name)
		icon_html = (
			f'<img class="tournament-row-icon" src="/tournament-icons/{quote(icon_name, safe="")}" '
			f'alt="" loading="lazy">'
			if icon_name else ""
		)
		tournament_href = html.escape(
			tournament_detail_href(tournament_name, player_name),
			quote=True,
		)
		rows.append(
			"<tr>"
			f'<td class="tournament-name-cell"><a class="tournament-link" href="{tournament_href}">'
			f'{icon_html}<span>{html.escape(tournament_name)}</span></a></td>'
			f'<td>{placing_result["matches"]}</td>'
			f'<td class="{placing_css_class(placing_result["rank"])}">'
			f'{ordinal_place(placing_result["rank"])}</td>'
			"</tr>"
		)
	if not rows:
		return ""
	return (
		'<section class="tournament-list standings-only-list">'
		'<header class="tournament-list-heading"><h3>Piazzamenti nei nuovi tornei</h3>'
		'<p>Dati standings; impatti non presenti nel report</p></header>'
		'<div class="table-scroll"><table class="result-table tournament-table">'
		'<thead><tr><th>Torneo</th><th>Set</th><th>Placing</th></tr></thead>'
		f'<tbody>{"".join(rows)}</tbody></table></div></section>'
	)


def previous_rankings_markup(player_name):
	rankings = previous_rankings_for_player(player_name)
	if not rankings:
		return "", ""
	cards = []
	for entry in rankings:
		placement = "HM" if entry["place"] == "HM" else f'#{entry["place"]}'
		placement_class = "previous-honorable" if entry["place"] == "HM" else ""
		cards.append(
			'<article class="previous-ranking-card">'
			f'<span>{html.escape(entry["period"])}</span>'
			f'<strong class="{placement_class}">{placement}</strong></article>'
		)
	cards_html = "".join(cards)
	section = (
		'<section class="panel" id="previous-rankings"><header class="section-heading">'
		'<div><div class="eyebrow">Historical placements</div>'
		'<h2>Classifiche precedenti</h2></div>'
		f'<p>{len(rankings)} risultati</p></header>'
		f'<div class="previous-ranking-grid">{cards_html}</div></section>'
	)
	return '<a href="#previous-rankings">Classifiche precedenti</a>', section


def render_player_page(player, report_text):
	profile_name = player["name"]
	profile_country_code = player.get("country_code", "")
	profile_flag = player["flag"]
	if player["type"] == "invaders":
		profile_name, suffix_country_code, suffix_flag = player_name_and_country(profile_name)
		profile_country_code = profile_country_code or suffix_country_code
		profile_flag = profile_flag or suffix_flag
	previous_rankings_nav, previous_rankings_html = previous_rankings_markup(profile_name)
	escaped_name = html.escape(profile_name)
	major_results = major_results_html(profile_name)
	tournament_results = parse_tournament_summary(report_text)
	tournaments_by_signed = sorted(
		tournament_results,
		key=lambda item: (item["signed_impact"], item["absolute_impact"]),
		reverse=True,
	)
	tournaments_by_absolute = sorted(
		tournament_results,
		key=lambda item: (item["absolute_impact"], item["signed_impact"]),
		reverse=True,
	)
	standings_only_tournaments = standings_only_tournaments_html(
		profile_name,
		tournament_results,
	)
	region_html = ""
	if player.get("region_icon"):
		region_html = (
			f'<img style="width:36px;height:36px;object-fit:contain;vertical-align:middle;margin-right:12px" '
			f'src="/region-icons/{quote(player["region_icon"], safe="")}" alt="">'
		)
	character_icon = player.get("character_icon")
	character_html = ""
	if character_icon:
		character_label = html.escape(Path(character_icon).stem)
		character_html = (
			f'<img class="profile-character" style="width:72px;height:72px;object-fit:contain;vertical-align:middle;margin-right:12px" src="/icons/{quote(character_icon, safe="")}" '
			f'alt="{character_label}" title="{character_label}">'
		)
	flag_html = country_flag_markup(profile_country_code, "player-flag", profile_flag)
	player_title = f'{flag_html}<span class="profile-name">{escaped_name}</span>'
	aggregate_cards = []
	for line in report_text.splitlines():
		match = re.match(r"Record vs (Top 20 ITA|Top 50 ITA|Tutti):\s*(.+)$", line)
		if match:
			aggregate_cards.append(
				f'<div class="record-card"><span>{html.escape(match.group(1))}</span><strong>{html.escape(match.group(2))}</strong></div>'
			)
	aggregate_html = "".join(aggregate_cards) or '<p class="empty-note">Nessun riepilogo disponibile.</p>'
	profile_stats = [
		("Win rate", player["winrate"], "Across recorded sets"),
		("Tournaments", player["tournaments"], "Events attended"),
		("Sets played", player["sets"], "Recorded sets"),
		("Opponents", player["opponents"], "Unique matchups"),
	]
	profile_stats_html = "".join(
		f'<article class="metric-card"><span>{html.escape(label)}</span>'
		f'<strong>{html.escape(str(value))}</strong><small>{html.escape(note)}</small></article>'
		for label, value, note in profile_stats
	)

	wins = []
	losses = []
	report_keys = {report_name_key(path.stem) for path in REPORT_DIR.glob("*.txt")}
	head_to_head_pattern = re.compile(
		r"^vs\s+(.+?)\s+\(#([^)]+)\)\s+\|\s+(\d+)-(\d+).*?"
		r"Vitt Tot ≈\s*([-+]?\d+(?:\.\d+)?).*?"
		r"\|\s+Sconf Tot ≈\s*([-+]?\d+(?:\.\d+)?).*?"
		r"\|\s+Tot ≈\s*([-+]?\d+(?:\.\d+)?)(?:\s*\([^)]*\))?"
		r"(?:\s*\|\s+Tournaments:\s*(.*))?\s*$"
	)
	for line in report_text.splitlines():
		match = head_to_head_pattern.match(line)
		if not match:
			continue
		entry = {
			"opponent": match.group(1).strip(),
			"rank": match.group(2),
			"record": f"{match.group(3)}-{match.group(4)}",
			"win_impact": float(match.group(5)),
			"loss_impact": float(match.group(6)),
			"total_impact": float(match.group(7)),
			"tournaments": (match.group(8) or "").strip(),
		}
		if int(match.group(3)) > 0:
			wins.append(entry)
		if int(match.group(4)) > 0:
			losses.append(entry)
	wins.sort(key=lambda item: (item["win_impact"], item["total_impact"]), reverse=True)
	losses.sort(key=lambda item: (item["loss_impact"], item["total_impact"]))
	win_rows = "".join(
		"<tr>"
		f'<td><span class="opponent-summary">{opponent_link_markup(item["opponent"], report_keys)}'
		f'<span class="rank-label">#{html.escape(item["rank"])}</span></span></td>'
		f'<td>{item["record"]}</td>'
		f'<td class="tournament-list-cell">{html.escape(item["tournaments"]) or "—"}</td>'
		f'<td class="impact-win">{item["win_impact"]:.3f}</td>'
		f'<td>{item["total_impact"]:.3f}</td>'
		"</tr>"
		for item in wins
	) or '<tr><td colspan="5" class="muted">Nessuna vittoria registrata.</td></tr>'
	loss_rows = "".join(
		"<tr>"
		f'<td><span class="opponent-summary">{opponent_link_markup(item["opponent"], report_keys)}'
		f'<span class="rank-label">#{html.escape(item["rank"])}</span></span></td>'
		f'<td>{item["record"]}</td>'
		f'<td class="tournament-list-cell">{html.escape(item["tournaments"]) or "—"}</td>'
		f'<td class="impact-loss">{item["loss_impact"]:.3f}</td>'
		f'<td>{item["total_impact"]:.3f}</td>'
		"</tr>"
		for item in losses
	) or '<tr><td colspan="5" class="muted">Nessuna sconfitta registrata.</td></tr>'

	tournament_highlights = []
	for line in report_text.splitlines():
		match = re.match(r"\s+- (Most impactful \(by Abs\)|Best tournament \(by Signed\)|Worst tournament \(by Signed\)):\s*(.+)$", line)
		if match:
			tournament_name, separator, result = match.group(2).partition(" -> ")
			tournament_name = tournament_title(tournament_name)
			icon_name = tournament_icon_for(tournament_name)
			icon_html = (
				f'<img class="tournament-icon" src="/tournament-icons/{quote(icon_name, safe="")}" '
				f'alt="" loading="lazy">'
				if icon_name else ""
			)
			result_html = f'<p class="tournament-result">{html.escape(result)}</p>' if separator else ""
			tournament_href = tournament_detail_href(tournament_name, profile_name)
			tournament_name_html = html.escape(tournament_name)
			if tournament_href:
				tournament_href = html.escape(tournament_href, quote=True)
				tournament_name_html = (
					f'<a class="tournament-link" href="{tournament_href}">'
					f'{tournament_name_html}</a>'
				)
			tournament_highlights.append(
				f'<article class="highlight"><div class="tournament-heading">{icon_html}'
				f'<div class="tournament-copy"><span>{html.escape(match.group(1))}</span>'
				f'<strong>{tournament_name_html}</strong></div></div>{result_html}</article>'
			)
	tournament_html = "".join(tournament_highlights) or '<p class="muted">Nessun riepilogo tornei disponibile.</p>'
	escaped_report = html.escape(report_text)
	rank_value = str(player["rank"])
	try:
		numeric_rank = float(rank_value)
		if numeric_rank.is_integer():
			rank_value = str(int(numeric_rank))
	except ValueError:
		pass
	rank_label = "Invader" if player["type"] == "invaders" else f'#{html.escape(rank_value)}'
	rating_marker = (
		'<sup class="manual-marker" aria-label="Manual rating" title="Manual rating">*</sup>'
		if player["rating_source"] == "Manual" else ""
	)

	replacements = {
		"__PLAYER_AVATAR__": f'{region_html}{character_html}',
		"__PLAYER_TITLE__": player_title,
		"__PREVIOUS_RANKINGS_NAV__": previous_rankings_nav,
		"__PREVIOUS_RANKINGS__": previous_rankings_html,
		"__PLAYER_RANK__": rank_label,
		"__PLAYER_RATING__": html.escape(str(player["rating"])),
		"__PLAYER_RATING_MARKER__": rating_marker,
		"__PLAYER_STATS__": profile_stats_html,
		"__AGGREGATE_CARDS__": aggregate_html,
		"__BEST_WINS__": win_rows,
		"__WORST_LOSSES__": loss_rows,
		"__MAJOR_RESULTS__": major_results,
		"__TOURNAMENT_HIGHLIGHTS__": tournament_html,
		"__TOURNAMENT_COUNT__": str(len(tournament_results)),
		"__TOURNAMENT_SIGNED_ROWS__": tournament_rows_html(tournaments_by_signed, profile_name),
		"__TOURNAMENT_ABS_ROWS__": tournament_rows_html(tournaments_by_absolute, profile_name),
		"__STANDINGS_ONLY_TOURNAMENTS__": standings_only_tournaments,
		"__FULL_REPORT__": escaped_report,
	}
	page = re.sub(
		r"__(?:PLAYER_AVATAR|PLAYER_TITLE|PREVIOUS_RANKINGS_NAV|PREVIOUS_RANKINGS|PLAYER_RANK|PLAYER_RATING|PLAYER_RATING_MARKER|PLAYER_STATS|AGGREGATE_CARDS|BEST_WINS|WORST_LOSSES|MAJOR_RESULTS|TOURNAMENT_HIGHLIGHTS|TOURNAMENT_COUNT|TOURNAMENT_SIGNED_ROWS|TOURNAMENT_ABS_ROWS|STANDINGS_ONLY_TOURNAMENTS|FULL_REPORT)__",
		lambda match: replacements[match.group(0)],
		PLAYER_PAGE,
	)
	return page.encode("utf-8")


PAGE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Player Index</title><link rel="icon" type="image/png" href="/bafforank-logo.png">
<style>
:root{color-scheme:dark;--bg:#0b0e13;--panel:#121720;--line:#27313e;--text:#edf1f6;--muted:#8793a4;--accent:#c8f169}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}.wrap{max-width:1450px;margin:auto;padding:28px 30px 48px}.top{display:flex;justify-content:space-between;align-items:center;margin-bottom:32px}.brand{font-weight:800;letter-spacing:.06em}.brand small{display:block;color:var(--muted);font-size:10px;font-weight:500;letter-spacing:.14em}.source{color:var(--muted);font-size:12px}.hero{display:flex;justify-content:space-between;align-items:end;gap:15px;margin-bottom:22px}.eyebrow{color:var(--accent);font-size:11px;text-transform:uppercase;letter-spacing:.15em;font-weight:700}.hero h1{font-size:34px;letter-spacing:-.04em;margin:5px 0}.hero p{color:var(--muted);margin:0}.upload,.control{border:1px solid var(--line);border-radius:8px;background:var(--panel);color:var(--text);padding:9px 12px}.upload{position:relative;cursor:pointer;font-weight:650}.upload input{position:absolute;inset:0;width:100%;opacity:0;cursor:pointer}.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:16px}.stat,.box{background:var(--panel);border:1px solid var(--line);border-radius:11px}.stat{padding:14px 17px}.label{color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.1em}.value{font-size:23px;font-weight:750;margin:4px 0}.sub{color:var(--muted);font-size:11px}.toolbar{display:flex;gap:9px;padding:13px;border-bottom:1px solid var(--line);align-items:center}.search{flex:1;min-width:160px;background:#0d1219;border:1px solid var(--line);border-radius:8px;color:var(--text);padding:9px 11px}.count{color:var(--muted);white-space:nowrap;font-size:12px}.tabs{display:flex;gap:5px;padding:0 12px;background:#10151d;border-bottom:1px solid var(--line)}.tab{border:0;background:none;color:var(--muted);padding:11px;border-bottom:2px solid transparent;cursor:pointer}.tab.active{color:var(--accent);border-color:var(--accent)}.tablewrap{overflow:auto;max-height:68vh}table{width:100%;border-collapse:collapse;white-space:nowrap}thead{position:sticky;top:0;z-index:2;background:#151b24}th{position:relative;background:#151b24;color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.08em;text-align:right;padding:11px;border-bottom:1px solid var(--line)}th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}th:nth-child(2){min-width:180px}td{padding:9px 11px;border-bottom:1px solid #202833;text-align:right;color:#c7cfda;font-size:12px}tbody tr:hover{background:#19212c}td.name{color:var(--text);font-weight:650}td.name button{border:0;background:none;color:inherit;font-weight:inherit;cursor:pointer;padding:0}.ability{color:var(--accent);font-weight:700}.tier{color:#a7b3c2}.good{color:#b9e789}.bad{color:#ff9b8e}.empty{padding:35px;text-align:center;color:var(--muted)}.note{padding:12px;color:var(--muted);font-size:12px;border-top:1px solid var(--line)}.shade{display:none;position:fixed;inset:0;background:#05070bd0;z-index:2;align-items:center;justify-content:center;padding:18px}.shade.open{display:flex}.modal{width:min(650px,100%);max-height:85vh;overflow:auto;background:#151b24;border:1px solid #344050;border-radius:13px;padding:22px}.modalhead{display:flex;justify-content:space-between}.modal h2{margin:5px 0 15px;font-size:25px}.close{background:#202936;border:1px solid var(--line);color:var(--text);border-radius:7px;padding:5px 10px;cursor:pointer}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:14px}.card{padding:10px;background:#0d1219;border-radius:7px}.card span{display:block;color:var(--muted);font-size:10px;text-transform:uppercase}.detail{border-top:1px solid var(--line);padding:12px 0;white-space:pre-wrap;overflow-wrap:anywhere}.detail b{display:block;color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.09em}
@media(max-width:800px){.wrap{padding:18px 12px}.hero{align-items:start;flex-direction:column}.hero h1{font-size:29px}.stats{grid-template-columns:repeat(2,1fr)}.toolbar{flex-wrap:wrap}.search{flex-basis:100%}.count{width:100%}}
.metric-filter{border:0;background:none;color:inherit;font:inherit;padding:0;cursor:pointer;border-bottom:1px dotted transparent}.metric-filter:hover,.metric-filter.active{color:var(--accent);border-bottom-color:currentColor}.filterbar{display:flex;align-items:center;gap:7px;flex-wrap:wrap;padding:9px 13px;border-bottom:1px solid var(--line);color:var(--muted);font-size:11px}.filterbar[hidden]{display:none}.filter-chip{border:1px solid var(--line);border-radius:999px;background:#1a222e;color:var(--text);padding:4px 9px;cursor:pointer}.filter-chip:hover{border-color:var(--accent);color:var(--accent)}.filter-clear{border:0;background:none;color:var(--muted);text-decoration:underline;cursor:pointer}.tabs{overflow-x:auto}.tab{white-space:nowrap}
.player-link{color:inherit;text-decoration:none}.player-link:hover{color:var(--accent);text-decoration:underline}.character-icon{width:30px;height:30px;object-fit:contain;vertical-align:middle;margin-right:7px}.region-icon{width:24px;height:24px;object-fit:contain;vertical-align:middle;margin-right:8px}.region-icon,.character-icon{cursor:pointer;transition:transform .15s,filter .15s}.region-icon:hover,.character-icon:hover,.region-icon:focus-visible,.character-icon:focus-visible,.region-icon.active,.character-icon.active{filter:drop-shadow(0 0 5px var(--accent));transform:scale(1.08);outline:none}.profile-character{width:72px;height:72px;object-fit:contain;vertical-align:middle;margin-right:12px}.country-flag{width:20px;height:14px;object-fit:cover;vertical-align:middle;margin-right:5px;border-radius:2px}.country-flag-fallback{margin-right:5px;font-family:"Segoe UI Emoji",sans-serif}.rating{color:var(--accent);font-weight:700}.manual-marker{margin-left:2px;color:var(--muted);font-size:.72em;vertical-align:super;cursor:help}
.brand-home{display:flex;align-items:center;gap:10px;min-width:0;color:inherit;text-decoration:none}.brand-home:hover .brand{color:var(--accent)}.brand-logo{display:block;width:58px;height:58px;flex:none;object-fit:contain}
@media(max-width:600px){.top{gap:10px}.brand-home{gap:8px}.brand-logo{width:44px;height:44px}.source{text-align:right;max-width:42%;overflow-wrap:anywhere}}
.hero-controls{display:flex;align-items:end;gap:10px;flex-wrap:wrap}.ranking-date-label{display:grid;gap:4px;color:var(--muted);font-size:11px}.rank-up{color:#b9e789;font-weight:700}.rank-down{color:#ff9b8e;font-weight:700}.rank-new{color:#8eb8ff;font-size:10px;font-weight:700;text-transform:uppercase}.rank-stable{color:var(--muted)}th:nth-child(2){min-width:0}th:nth-child(3){min-width:180px;text-align:left}td:nth-child(3){text-align:left}
</style></head><body><main class="wrap">
<header class="top"><a class="brand-home" href="./index.html"><img class="brand-logo" src="./bafforank-logo.png" alt="Bafforank"><span class="brand">PLAYER INDEX<small>COMPETITIVE CATALOGUE</small></span></a><div class="source" id="source">Loading rankings…</div></header>
<section class="hero"><div><div class="eyebrow">Bradley–Terry · player rankings</div><h1>Player rankings</h1><p>Browse player abilities, results, rivalries and tournament records.</p></div><div class="hero-controls"><label class="ranking-date-label" for="ranking-date">Ranking date<select id="ranking-date" class="control"></select></label><label class="upload">Load rankings TXT<input id="file" type="file" accept=".txt,text/plain"></label></div></section>
<section class="stats"><div class="stat"><div class="label">Players indexed</div><div class="value" id="total">—</div><div class="sub">Ranked and invader entries</div></div><div class="stat"><div class="label">Top rating</div><div class="value" id="best">—</div><div class="sub" id="bestname">Highest rated player</div></div><div class="stat"><div class="label">Invaders</div><div class="value" id="invaders">—</div><div class="sub">International entries</div></div></section>
<section class="box"><div class="toolbar"><input id="search" class="search" placeholder="Search players…" autocomplete="off"><select id="sort" class="control"><option value="rank">Sort: rank</option><option value="rating">Rating</option><option value="winrate">Win rate</option><option value="tournaments">Tournaments</option><option value="tier-1">A tier tournaments</option><option value="tier-2">B tier tournaments</option><option value="tier-3">C tier tournaments</option><option value="tier-4">D tier tournaments</option><option value="name">Name</option></select><select id="direction" class="control"><option value="top">Top first</option><option value="bottom">Bottom first</option></select><select id="filter" class="control"><option value="all">Any win rate</option><option value="60">60%+</option><option value="75">75%+</option><option value="low">Below 50%</option></select><span class="count" id="count"></span></div>
<nav class="tabs"><button class="tab" data-tab="all">All players</button><button class="tab" data-tab="rankings">Ranked</button><button class="tab" data-tab="invaders">Invaders</button><button class="tab active" data-tab="qualified">Ranking Qualified</button></nav><div class="filterbar" id="filterbar" hidden></div><div class="tablewrap"><table><thead><tr><th>Rank</th><th>Change</th><th>Player</th><th>Rating</th><th>Manual</th><th>Tournaments</th><th>S+</th><th>A</th><th>B</th><th>C</th><th>D</th><th>Sets</th><th>Opponents</th><th>Win rate</th><th>Top 20</th><th>Top 50</th></tr></thead><tbody id="rows"></tbody></table><div class="empty" id="empty" hidden>No matching players.</div></div><div class="note">Click a player for full details; click metrics, region logos or character icons to filter. Character filters include every skin of that character. The Rating column uses Manual whenever it differs from Ability; manually chosen values are marked. Ranking Qualified includes ranked players with 3+ tournaments and at least one S+/A/B/C result. The change column compares the selected ranking with the previous date.</div></section></main>
<script>
let data=[],rankings=[],selectedRanking=0,tab='qualified',metricFilters={},communityIncludeMap={};const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),n=x=>parseFloat(String(x||'').replace(/[^\d.-]/g,''))||0,filterNames={rating:'Rating',manual:'Manual',tournaments:'Tournaments','tier-0':'S+ tier','tier-1':'A tier','tier-2':'B tier','tier-3':'C tier','tier-4':'D tier',sets:'Sets',opponents:'Opponents',winrate:'Win rate',top20:'Top 20',top50:'Top 50',region_icon:'Region icon',character_group:'Character'};
function metricButton(field,value){const label=filterNames[field],selected=metricFilters[field]===String(value);return `<button type="button" class="metric-filter${selected?' active':''}" data-filter-field="${field}" data-filter-value="${esc(value)}" title="Click to filter by ${label}: ${esc(value)}">${esc(value)}</button>`}
function filterValueLabel(field,value){return field==='region_icon'?value.replace(/\.png$/i,''):value}
function regionFilterIncludes(icon){return communityIncludeMap[icon]||[icon]}
function regionMarker(p){if(!p.region_icon)return '';const active=metricFilters.region_icon&&regionFilterIncludes(metricFilters.region_icon).includes(p.region_icon)?' active':'';return `<img class="region-icon${active}" data-icon-filter="region_icon" data-filter-value="${esc(p.region_icon)}" src="/region-icons/${encodeURIComponent(p.region_icon)}" alt="" role="button" tabindex="0" aria-label="Filter by region logo" title="Filter by region logo" loading="lazy">`}
function characterIcon(p){if(!p.character_icon||!p.character_group)return '';const label=p.character_icon.replace(/\.png$/i,'');const active=metricFilters.character_group===p.character_group?' active':'';const filterTitle=`Filter by ${p.character_group} (all skins)`;return `<img class="character-icon${active}" data-icon-filter="character_group" data-filter-value="${esc(p.character_group)}" src="/icons/${encodeURIComponent(p.character_icon)}" alt="${esc(label)}" title="${esc(filterTitle)}" role="button" tabindex="0" aria-label="${esc(filterTitle)}" loading="lazy">`}
function flagIcon(p){if(!p.flag)return '';return p.country_flag_svg?`<img class="country-flag" src="/flags/${encodeURIComponent(p.country_code)}.svg" alt="${esc(p.country_code)} flag" title="${esc(p.country_code)}" loading="lazy">`:`<span class="country-flag-fallback" title="${esc(p.country_code)}">${p.flag}</span> `}
function toggleIconFilter(icon){const{iconFilter,filterValue}=icon.dataset;if(metricFilters[iconFilter]===filterValue)delete metricFilters[iconFilter];else metricFilters[iconFilter]=filterValue;render()}
function isQualified(p){return p.type==='rankings'&&n(p.tournaments)>=3&&p.tiers.slice(0,4).some(t=>n(t)>0)}
function updateFilterbar(){const filters=Object.entries(metricFilters);$('#filterbar').hidden=!filters.length;$('#filterbar').innerHTML=filters.length?`Filtered by: ${filters.map(([field,value])=>`<button class="filter-chip" data-clear-filter="${field}">${filterNames[field]}: ${esc(filterValueLabel(field,value))} ×</button>`).join('')}<button class="filter-clear" data-clear-all>Clear filters</button>`:''}
function rankMapForPlayers(players,selectedTab){
 const group=selectedTab==='qualified'?players.filter(isQualified):[...players];
 group.sort((a,b)=>n(b.rating)-n(a.rating)||a.source_order-b.source_order);
 const ranks=new Map();
 for(let i=0;i<group.length;i++){
  const player=group[i],rank=i+1;
  ranks.set(player,rank);
  for(const key of player.comparison_keys||[player.name.toLowerCase().trim()]){const comparisonKey=`${player.type}:${key}`;if(!ranks.has(comparisonKey))ranks.set(comparisonKey,rank)}
 }
 return ranks;
}
function rankMapForTab(){return rankMapForPlayers(data,tab)}
function rankChangeMarkup(player,currentRank,previousRanks){
 if(!previousRanks)return '<span class="rank-stable" title="No earlier ranking">—</span>';
 let previousRank;
 for(const key of player.comparison_keys||[player.name.toLowerCase().trim()]){previousRank=previousRanks.get(`${player.type}:${key}`);if(previousRank!==undefined)break}
 if(previousRank===undefined)return '<span class="rank-new" title="Not present in the previous ranking">New</span>';
 const change=previousRank-currentRank;
 if(!change)return '<span class="rank-stable" title="Same position">=</span>';
 const amount=Number.isInteger(Math.abs(change))?Math.abs(change):Number(Math.abs(change).toFixed(2));
 return change>0?`<span class="rank-up" title="Moved up ${amount}">↑ ${amount}</span>`:`<span class="rank-down" title="Moved down ${amount}">↓ ${amount}</span>`;
}
function render(){
 const q=$('#search').value.toLowerCase().trim(),sort=$('#sort').value,topFirst=$('#direction').value==='top',filter=$('#filter').value;
 const rankByPlayer=rankMapForTab();
 const previousRanks=selectedRanking>0?rankMapForPlayers(rankings[selectedRanking-1].players,tab):null;
 let a=data.filter(p=>(tab==='all'||(tab==='qualified'?isQualified(p):p.type===tab))&&(!q||`${p.name} ${p.rank} ${p.rating} ${p.manual}`.toLowerCase().includes(q)));
 if(filter==='60')a=a.filter(p=>n(p.winrate)>=60);
 if(filter==='75')a=a.filter(p=>n(p.winrate)>=75);
 if(filter==='low')a=a.filter(p=>n(p.winrate)<50);
 a=a.filter(p=>Object.entries(metricFilters).every(([field,value])=>field==='region_icon'?regionFilterIncludes(value).includes(p.region_icon):field.startsWith('tier-')?p.tiers[Number(field.slice(5))]===value:String(p[field])===value));
 a.sort((x,y)=>{const direction=topFirst?1:-1;if(sort==='rank')return(rankByPlayer.get(x)-rankByPlayer.get(y))*direction;if(sort==='name')return x.name.localeCompare(y.name)*direction;const value=player=>sort.startsWith('tier-')?n(player.tiers[Number(sort.slice(5))]):n(player[sort]);return(value(x)-value(y))*-direction});
 $('#count').textContent=`${a.length} player${a.length===1?'':'s'}`;
 $('#empty').hidden=!!a.length;
 $('#rows').innerHTML=a.map(p=>`<tr><td>${esc(rankByPlayer.get(p))}</td><td>${rankChangeMarkup(p,rankByPlayer.get(p),previousRanks)}</td><td class="name">${regionMarker(p)}${characterIcon(p)}<a class="player-link" href="/player?name=${encodeURIComponent(p.name)}">${flagIcon(p)}${esc(p.name)}</a></td><td class="rating">${metricButton('rating',p.rating)}${p.rating_source==='Manual'?'<sup class="manual-marker" title="Manual rating selected over Ability rating" aria-label="Manual rating selected over Ability rating">*</sup>':''}</td><td>${metricButton('manual',p.manual)}</td><td>${metricButton('tournaments',p.tournaments)}</td>${p.tiers.map((t,i)=>`<td class="tier">${metricButton(`tier-${i}`,t)}</td>`).join('')}<td>${metricButton('sets',p.sets)}</td><td>${metricButton('opponents',p.opponents)}</td><td class="${n(p.winrate)>=50?'good':'bad'}">${metricButton('winrate',p.winrate)}</td><td>${metricButton('top20',p.top20)}</td><td>${metricButton('top50',p.top50)}</td></tr>`).join('');
 updateFilterbar();
}
function stats(){let r=data.filter(p=>p.type==='rankings'),best=[...r].sort((a,b)=>n(b.rating)-n(a.rating))[0];$('#total').textContent=data.length.toLocaleString();$('#best').textContent=best?.rating||'—';$('#bestname').textContent=best?.name||'Highest rated player';$('#invaders').textContent=data.filter(p=>p.type==='invaders').length}
function selectRanking(index){selectedRanking=Number(index);data=rankings[selectedRanking].players;$('#source').textContent=rankings[selectedRanking].source;stats();render()}
async function load(){try{const r=await fetch('/api/players'),j=await r.json();communityIncludeMap=j.community_include_map||{};rankings=j.rankings?.length?j.rankings:[{date_label:j.source,source:j.source,players:j.players}];const select=$('#ranking-date');select.innerHTML=rankings.map((ranking,index)=>`<option value="${index}">${esc(ranking.date_label||ranking.source)}</option>`).join('');selectedRanking=rankings.length-1;select.value=String(selectedRanking);select.disabled=rankings.length<2;selectRanking(selectedRanking)}catch(e){$('#source').textContent='Start the local server to load rankings.'}}
$('#ranking-date').addEventListener('change',e=>selectRanking(e.target.value));
$('#rows').addEventListener('click',e=>{const icon=e.target.closest('img[data-icon-filter]');if(icon){e.preventDefault();toggleIconFilter(icon);return}const b=e.target.closest('button.metric-filter');if(!b)return;const{filterField,filterValue}=b.dataset;if(metricFilters[filterField]===filterValue)delete metricFilters[filterField];else metricFilters[filterField]=filterValue;render()});
$('#rows').addEventListener('keydown',e=>{if(e.key!=='Enter'&&e.key!==' ')return;const icon=e.target.closest('img[data-icon-filter]');if(!icon)return;e.preventDefault();toggleIconFilter(icon)});
$('#filterbar').addEventListener('click',e=>{const b=e.target.closest('[data-clear-filter]');if(b){delete metricFilters[b.dataset.clearFilter];render();return}if(e.target.closest('[data-clear-all]')){metricFilters={};render()}});
['search','sort','direction','filter'].forEach(id=>$('#'+id).addEventListener(id==='search'?'input':'change',render));
document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>{tab=b.dataset.tab;document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('active',t===b));render()});
$('#file').onchange=async e=>{if(!e.target.files[0])return;let r=await fetch('/upload',{method:'POST',headers:{'Content-Type':'text/plain'},body:await e.target.files[0].text()});if(r.ok)load();else alert('Unable to load rankings file.');e.target.value=''};load();
</script></body></html>'''

PLAYER_PAGE = r'''<!doctype html><html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Player report</title><link rel="icon" type="image/png" href="/bafforank-logo.png">
<style>
:root{color-scheme:dark;--bg:#090d12;--panel:#111821;--panel-raised:#151f2a;--line:#263340;--text:#eef3f8;--muted:#91a0b0;--accent:#c8f169;--blue:#8eb8ff}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:18px}
body{margin:0;background:radial-gradient(ellipse at 50% -18%,#20303b 0,transparent 42%),var(--bg);color:var(--text);font:14px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
.wrap{max-width:1240px;margin:auto;padding:26px 28px 60px}
.sitebar{display:flex;align-items:center;justify-content:space-between;margin-bottom:22px}
.back{display:inline-flex;align-items:center;gap:8px;color:var(--muted);text-decoration:none;font-size:12px;font-weight:650}
.back:hover{color:var(--accent)}
.brand{color:#dce5ed;font-size:11px;font-weight:800;letter-spacing:.12em;text-align:right}
.brand small{display:block;color:var(--muted);font-size:9px;font-weight:500;letter-spacing:.16em;margin-top:2px}
.brand-home{display:flex;align-items:center;gap:9px;color:inherit;text-decoration:none}
.brand-logo{display:block;width:48px;height:48px;flex:none;object-fit:contain}
.profile-hero{position:relative;display:grid;grid-template-columns:minmax(0,1fr) 260px;gap:24px;align-items:center;overflow:hidden;padding:28px;border:1px solid #334250;border-radius:18px;background:linear-gradient(115deg,#18232e 0%,#111821 63%,#15202a 100%);box-shadow:0 18px 50px #0005}
.profile-hero:after{content:"";position:absolute;width:330px;height:330px;right:110px;top:-240px;border-radius:50%;background:#c8f16912;pointer-events:none}
.identity{display:flex;align-items:center;gap:22px;min-width:0}
.player-avatar{display:flex;align-items:center;flex:none;gap:2px}
.player-avatar .profile-character{width:82px;height:82px}
.identity-copy{min-width:0}
.eyebrow{color:var(--accent);font-size:10px;letter-spacing:.16em;text-transform:uppercase;font-weight:800}
.profile-title{display:flex;align-items:center;gap:9px;margin:5px 0 2px;font-size:clamp(28px,4vw,43px);line-height:1.1;letter-spacing:-.045em;overflow-wrap:anywhere}
.profile-name{display:block;min-width:0;overflow-wrap:anywhere}
.player-flag{display:inline-block;flex:0 0 20px;width:20px;height:14px;object-fit:cover;border-radius:2px;letter-spacing:0}
.hero-side{position:relative;z-index:1;display:grid;grid-template-columns:.9fr 1.1fr;gap:9px}
.rank-chip,.score-card{display:flex;flex-direction:column;justify-content:center;min-height:86px;padding:13px;border:1px solid #ffffff12;border-radius:12px;background:#080d13a8}
.rank-chip span,.score-card span{color:var(--muted);font-size:9px;font-weight:750;letter-spacing:.12em;text-transform:uppercase}
.rank-chip strong{margin-top:5px;font-size:23px}
.score-card strong{margin-top:2px;color:var(--accent);font-size:25px;line-height:1.2}
.manual-marker{margin-left:2px;color:var(--muted);font-size:.58em;vertical-align:super}
.score-card span{white-space:nowrap}
.section-nav{position:sticky;top:0;z-index:5;display:flex;gap:5px;overflow:auto;margin:18px 0;padding:7px;border:1px solid var(--line);border-radius:12px;background:#0c1118ed;backdrop-filter:blur(12px)}
.section-nav a{flex:none;padding:8px 12px;border-radius:8px;color:var(--muted);font-size:11px;font-weight:700;text-decoration:none}
.section-nav a:hover,.section-nav a:focus-visible{background:#202b36;color:var(--accent);outline:none}
.panel{margin:14px 0;padding:21px;border:1px solid var(--line);border-radius:14px;background:linear-gradient(145deg,#131b24,#10161e)}
.section-heading{display:flex;align-items:end;justify-content:space-between;gap:12px;margin-bottom:16px}
.section-heading h2{margin:3px 0 0;font-size:19px;letter-spacing:-.02em}
.section-heading p{margin:0;color:var(--muted);font-size:11px}
.previous-ranking-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:9px}
.previous-ranking-card{display:flex;align-items:center;justify-content:space-between;gap:12px;min-width:0;padding:12px;border:1px solid #ffffff0b;border-radius:10px;background:#0b1118}
.previous-ranking-card span{color:var(--muted);font-size:11px;line-height:1.35}
.previous-ranking-card strong{flex:none;padding:5px 8px;border-radius:7px;background:#18222c;color:var(--accent);font-size:13px}
.previous-ranking-card strong.previous-honorable{color:#d5b6ff}
.metric-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.metric-card{min-width:0;padding:14px;border:1px solid #ffffff0b;border-radius:11px;background:#0b1118}
.metric-card span,.record-card span,.highlight span{display:block;color:var(--muted);font-size:9px;font-weight:750;letter-spacing:.11em;text-transform:uppercase}
.metric-card strong{display:block;margin:5px 0 2px;font-size:22px;letter-spacing:-.02em}
.metric-card small{color:#718091;font-size:10px}
.records-heading{display:flex;align-items:center;gap:10px;margin:22px 0 10px}
.records-heading:after{content:"";height:1px;flex:1;background:var(--line)}
.records-heading h3{margin:0;color:#dce4ec;font-size:12px;font-weight:750}
.record-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:9px}
.record-card{padding:13px;border:1px solid #ffffff0b;border-radius:10px;background:#0b1118}
.record-card strong{display:block;margin-top:5px;font-size:17px}
.table-scroll{overflow:auto;border:1px solid #ffffff0b;border-radius:10px}
.result-table{width:100%;border-collapse:collapse;white-space:nowrap}
.result-table th,.result-table td{padding:11px 13px;border-bottom:1px solid #ffffff0b;text-align:left}
.result-table th{background:#0d141c;color:var(--muted);font-size:9px;font-weight:800;letter-spacing:.1em;text-transform:uppercase}
.result-table td{color:#dce4ec;font-size:12px}
.result-table tbody tr:last-child td{border-bottom:0}
.result-table tbody tr:hover{background:#ffffff05}
.result-table td:last-child,.result-table th:last-child{text-align:right}
.result-table .tournament-list-cell{min-width:180px;max-width:320px;white-space:normal;line-height:1.4}
.major-results{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.major-result-card{min-width:0;padding:14px;border:1px solid #ffffff0b;border-radius:11px;background:#0b1118;text-align:center}
.major-logo{position:relative;width:72px;height:72px;margin:0 auto 4px}
.major-icon{display:block;width:100%;height:100%;border-radius:9px;object-fit:cover}
.major-tier{position:absolute;right:-7px;bottom:-4px;min-width:25px;padding:2px 5px;border:1px solid #0b1118;border-radius:6px;background:var(--accent);color:#10170a;font-size:10px;font-weight:900}
.major-event-name{display:flex;align-items:center;justify-content:center;min-height:34px;margin:9px 0;color:#dce4ec;font-size:11px;font-weight:700;line-height:1.35}
.major-place{padding:8px;border:1px solid #ffffff0b;border-radius:8px;background:#151e28;color:#fff;font-size:18px;font-weight:850;font-variant:small-caps}
.placing-gold{color:#ffd76a!important}
.placing-silver{color:#e1e8f0!important}
.placing-bronze{color:#e8a174!important}
.opponent-icons{display:inline-flex;align-items:center;gap:3px;margin-right:7px;vertical-align:middle}
.opponent-icons img{display:block;object-fit:contain}
.opponent-region-icon{width:20px;height:20px}
.opponent-character-icon{width:25px;height:25px}
.country-flag{display:inline-block;flex:0 0 20px;width:20px;height:14px;object-fit:cover;vertical-align:middle;margin-right:5px;border-radius:2px}
.country-flag-fallback{margin-right:5px;font-family:"Segoe UI Emoji",sans-serif}
.opponent-summary{display:inline-flex;align-items:center;gap:7px;min-width:0;vertical-align:middle}
.opponent{min-width:0;font-weight:750;overflow-wrap:anywhere}
.opponent-link{display:inline-flex;align-items:center;min-width:0;color:inherit;text-decoration:none}
.opponent-link:hover .opponent,.opponent-link:focus-visible .opponent{color:var(--accent);text-decoration:underline}
.rank-label{flex:none;margin-left:0;color:var(--muted);font-size:10px;white-space:nowrap}
.impact-win{color:var(--accent)!important;font-variant-numeric:tabular-nums}
.impact-loss{color:#ff9b8e!important;font-variant-numeric:tabular-nums}
.highlights{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}
.highlight{min-width:0;padding:14px;border:1px solid #ffffff0b;border-radius:11px;background:#0b1118}
.tournament-heading{display:flex;align-items:center;gap:12px;min-height:58px}
.tournament-icon{flex:0 0 56px;width:56px;height:56px;border-radius:9px;object-fit:contain}
.tournament-copy{min-width:0}
.highlight strong{display:block;margin-top:7px;color:#e7edf3;font-size:12px;line-height:1.55;overflow-wrap:anywhere}
.tournament-result{margin:10px 0 0;padding-top:9px;border-top:1px solid #ffffff0b;color:#acb8c5;font-size:11px;line-height:1.5;overflow-wrap:anywhere}
.tournament-lists{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:14px}
.tournament-list{min-width:0;padding:15px;border:1px solid #ffffff0b;border-radius:12px;background:#0b1118}
.tournament-list-heading{margin:0 0 12px}
.tournament-list-heading h3{margin:0;color:#e7edf3;font-size:13px}
.tournament-list-heading p{margin:3px 0 0;color:var(--muted);font-size:10px}
.tournament-table .tournament-name-cell{display:flex;align-items:center;gap:8px;min-width:190px;white-space:normal}
.tournament-row-icon{width:34px;height:34px;flex:0 0 34px;border-radius:7px;object-fit:contain}
.tournament-table .tournament-name-cell .tournament-link{display:flex;align-items:center;gap:8px;min-width:0}
.tournament-link{color:inherit;text-decoration:none}
.tournament-link:hover,.tournament-link:focus-visible{color:var(--accent);text-decoration:underline}
.muted{color:var(--muted)}
.empty-note{margin:0;padding:14px;color:var(--muted);font-size:12px}
.report-panel{padding:0;overflow:hidden}
.report-panel summary{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:17px 21px;cursor:pointer;list-style:none;font-size:14px;font-weight:750}
.report-panel summary::-webkit-details-marker{display:none}
.report-panel summary:after{content:"+";color:var(--accent);font-size:20px}
.report-panel[open] summary:after{content:"−"}
.report-panel[open] summary{border-bottom:1px solid var(--line)}
.report-panel pre{margin:0;max-height:75vh;overflow:auto;padding:18px;background:#0b1118;color:#d7deea;font:11px/1.6 ui-monospace,SFMono-Regular,Consolas,monospace;white-space:pre}
@media(max-width:800px){.wrap{padding:18px 14px 42px}.profile-hero{grid-template-columns:1fr;padding:21px}.hero-side{max-width:370px}.metric-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.major-results{grid-template-columns:repeat(2,minmax(0,1fr))}.tournament-lists{grid-template-columns:1fr}}
@media(max-width:520px){.brand{font-size:9px}.brand-logo{width:38px;height:38px}.brand-home{gap:6px}.profile-hero{padding:17px}.identity{align-items:flex-start;gap:12px}.player-avatar{padding-top:7px}.player-avatar .profile-character{width:55px;height:55px}.profile-title{font-size:29px}.hero-side{grid-template-columns:1fr 1fr}.panel{padding:15px}.section-heading h2{font-size:17px}.metric-card{padding:11px}.metric-card strong{font-size:19px}.result-table th,.result-table td{padding:9px 10px}.report-panel summary{padding:15px}}
</style></head><body><main class="wrap">
<header class="sitebar"><a class="back" href="/"><span aria-hidden="true">←</span> Torna alla classifica</a><a class="brand-home" href="/"><img class="brand-logo" src="/bafforank-logo.png" alt="Bafforank"><span class="brand">PLAYER INDEX<small>COMPETITIVE PLAYER DATA</small></span></a></header>
<section class="profile-hero">
<div class="identity"><div class="player-avatar">__PLAYER_AVATAR__</div><div class="identity-copy"><div class="eyebrow">Player profile · 27 dicembre 2026</div><h1 class="profile-title">__PLAYER_TITLE__</h1></div></div>
<div class="hero-side"><div class="rank-chip"><span>Placement</span><strong>__PLAYER_RANK__</strong></div><div class="score-card"><span>Rating</span><strong>__PLAYER_RATING____PLAYER_RATING_MARKER__</strong></div></div>
</section>
<nav class="section-nav" aria-label="Sezioni profilo"><a href="#overview">Overview</a>__PREVIOUS_RANKINGS_NAV__<a href="#wins">Vittorie</a><a href="#losses">Sconfitte</a><a href="#majors">Major</a><a href="#tournaments">Tornei</a><a href="#full-report">Report completo</a></nav>
<section class="panel" id="overview"><header class="section-heading"><div><div class="eyebrow">Season performance</div><h2>Panoramica</h2></div></header><div class="metric-grid">__PLAYER_STATS__</div><div class="records-heading"><h3>Record per fascia avversari</h3></div><div class="record-grid">__AGGREGATE_CARDS__</div></section>
__PREVIOUS_RANKINGS__
<section class="panel" id="wins"><header class="section-heading"><div><div class="eyebrow">Head-to-head</div><h2>Tutte le vittorie</h2></div><p>Ordinate per impatto positivo</p></header><div class="table-scroll"><table class="result-table"><thead><tr><th>Avversario</th><th>Record</th><th>Tornei</th><th>Impatto vittorie</th><th>Impatto totale</th></tr></thead><tbody>__BEST_WINS__</tbody></table></div></section>
<section class="panel" id="losses"><header class="section-heading"><div><div class="eyebrow">Head-to-head</div><h2>Tutte le sconfitte</h2></div><p>Le più pesanti in cima</p></header><div class="table-scroll"><table class="result-table"><thead><tr><th>Avversario</th><th>Record</th><th>Tornei</th><th>Impatto sconfitte</th><th>Impatto totale</th></tr></thead><tbody>__WORST_LOSSES__</tbody></table></div></section>
<section class="panel" id="majors"><header class="section-heading"><div><div class="eyebrow">Premier &amp; major events</div><h2>Piazzamenti nei major</h2></div><p></p></header><div class="major-results">__MAJOR_RESULTS__</div></section>
<section class="panel" id="tournaments"><header class="section-heading"><div><div class="eyebrow">Event history</div><h2>Rendimento nei tornei</h2></div><p>__TOURNAMENT_COUNT__ tornei nel report</p></header><div class="highlights">__TOURNAMENT_HIGHLIGHTS__</div><div class="tournament-lists">
<section class="tournament-list"><header class="tournament-list-heading"><h3>Impatto firmato · dal migliore al peggiore</h3><p>Ordine per impatto netto</p></header><div class="table-scroll"><table class="result-table tournament-table"><thead><tr><th>Torneo</th><th>Record</th><th>Tier</th><th>Placing</th><th>Signed</th><th>Abs</th></tr></thead><tbody>__TOURNAMENT_SIGNED_ROWS__</tbody></table></div></section>
<section class="tournament-list"><header class="tournament-list-heading"><h3>Impatto assoluto · dal maggiore al minore</h3><p>Ordine per volume totale dell'impatto</p></header><div class="table-scroll"><table class="result-table tournament-table"><thead><tr><th>Torneo</th><th>Record</th><th>Tier</th><th>Placing</th><th>Signed</th><th>Abs</th></tr></thead><tbody>__TOURNAMENT_ABS_ROWS__</tbody></table></div></section>
__STANDINGS_ONLY_TOURNAMENTS__
</div></section>
<details class="panel report-panel" id="full-report"><summary>Report completo <span class="muted">Dati originali</span></summary><pre>__FULL_REPORT__</pre></details>
</main></body></html>'''


def render_tournament_page(tournament_name, player_name=""):
	event = load_tournament_standings().get(tournament_key(tournament_name))
	if event is None:
		return None
	entries = event["entries"]
	report_keys = {report_name_key(path.stem) for path in REPORT_DIR.glob("*.txt")}
	rows = "".join(
		"<tr>"
		f'<td class="{placing_css_class(entry["rank"])}">{entry["rank"]}</td>'
		f'<td>{tournament_player_markup(entry["name"], report_keys)}</td>'
		f'<td>{entry["matches"]}</td>'
		"</tr>"
		for entry in entries
	) or '<tr><td colspan="3" class="empty-note">Nessun piazzamento disponibile.</td></tr>'
	title = html.escape(event["name"])
	icon_name = tournament_icon_for(event["name"])
	icon_html = (
		f'<img class="tournament-event-icon" src="/tournament-icons/{quote(icon_name, safe="")}" '
		f'alt="{html.escape(event["name"], quote=True)}" loading="lazy">'
		if icon_name else ""
	)
	back_href = (
		html.escape(f"/player?name={quote(player_name, safe='')}", quote=True)
		if player_name else "/"
	)
	back_label = "Torna al profilo" if player_name else "Torna alla classifica"
	return f'''<!doctype html><html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" type="image/png" href="/bafforank-logo.png">
<title>Piazzamenti · {title}</title>
<style>
:root{{color-scheme:dark;--bg:#090d12;--panel:#111821;--line:#263340;--text:#eef3f8;--muted:#91a0b0;--accent:#c8f169}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:14px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:900px;margin:auto;padding:28px 20px 50px}}a{{color:inherit}}
.back{{color:var(--muted);font-size:12px;text-decoration:none}}.back:hover{{color:var(--accent)}}
.panel{{margin-top:20px;padding:22px;border:1px solid var(--line);border-radius:14px;background:var(--panel)}}
.eyebrow{{color:var(--accent);font-size:10px;font-weight:800;letter-spacing:.15em;text-transform:uppercase}}
h1{{margin:4px 0;font-size:clamp(24px,5vw,36px);letter-spacing:-.03em}}.count{{margin:0;color:var(--muted);font-size:12px}}
.tournament-heading{{display:flex;align-items:center;gap:14px;margin-bottom:16px}}.tournament-event-icon{{width:64px;height:64px;flex:none;border-radius:10px;object-fit:contain}}
.table-scroll{{overflow:auto;border:1px solid #ffffff0b;border-radius:10px}}table{{width:100%;border-collapse:collapse;white-space:nowrap}}
th,td{{padding:10px 13px;border-bottom:1px solid #ffffff0b;text-align:left}}th{{background:#0d141c;color:var(--muted);font-size:9px;letter-spacing:.1em;text-transform:uppercase}}tbody tr:last-child td{{border-bottom:0}}
.placing-gold{{color:#ffd76a}}.placing-silver{{color:#e1e8f0}}.placing-bronze{{color:#e8a174}}.empty-note{{padding:16px;color:var(--muted)}}
.tournament-player{{display:inline-flex;align-items:center;gap:8px}}.opponent-icons{{display:inline-flex;align-items:center;gap:3px}}
.country-flag{{display:inline-block;flex:0 0 20px;width:20px;height:14px;object-fit:cover;vertical-align:middle;margin-right:5px;border-radius:2px}}
.country-flag-fallback{{margin-right:5px;font-family:"Segoe UI Emoji",sans-serif}}
.opponent-region-icon{{width:20px;height:20px;object-fit:contain}}.opponent-character-icon{{width:25px;height:25px;object-fit:contain}}
.opponent-link{{color:inherit;text-decoration:none}}.opponent-link:hover .opponent{{color:var(--accent);text-decoration:underline}}
</style></head><body><main>
<a class="back" id="back-link" href="{back_href}">← {back_label}</a>
<section class="panel"><div class="tournament-heading">{icon_html}<div>
<div class="eyebrow">Classifica torneo</div><h1>{title}</h1>
<p class="count">{len(entries)} partecipanti</p></div></div>
<div class="table-scroll"><table><thead><tr><th>Posizione</th><th>Giocatore</th><th>Set giocati</th></tr></thead>
<tbody>{rows}</tbody></table></div></section></main>
<script>
const playerPath=new URLSearchParams(location.search).get('player');
const profilePrefix='../players/';
const profileFile=playerPath&&playerPath.startsWith(profilePrefix)?playerPath.slice(profilePrefix.length):'';
if(/^[0-9]{{4}}[.]html$/.test(profileFile))document.querySelector('#back-link').href=playerPath;
</script></body></html>'''.encode("utf-8")


class App(BaseHTTPRequestHandler):
	def do_GET(self):
		path = urlparse(self.path).path
		if path == "/api/players":
			text = uploaded_text
			source = "Uploaded rankings file"
			if text is None:
				rankings = load_ranking_snapshots()
				latest = rankings[-1] if rankings else {
					"source": "Load the rankings TXT file",
					"players": [],
				}
				source = latest["source"]
				players = latest["players"]
				response = {"players": players, "rankings": rankings, "source": source}
			else:
				response = {"players": parse_data(text), "source": source}
			response["community_include_map"] = COMMUNITY_INCLUDE_MAP
			body = json.dumps(response, ensure_ascii=False).encode()
			kind = "application/json; charset=utf-8"
		elif path == "/tournament":
			query = parse_qs(urlparse(self.path).query)
			tournament_name = query.get("name", [""])[0]
			player_name = query.get("player", [""])[0]
			body = render_tournament_page(tournament_name, player_name)
			if body is None:
				self.send_error(404, "Tournament standings not found")
				return
			kind = "text/html; charset=utf-8"
		elif path.startswith("/flags/"):
			flag_name = unquote(path[len("/flags/"):])
			if not flag_name.casefold().endswith(".svg"):
				self.send_error(404)
				return
			country_code = flag_name[:-4].upper()
			flag_svg = country_flag_svg(country_code)
			if flag_svg is None:
				self.send_error(404)
				return
			body, kind = flag_svg.encode("utf-8"), "image/svg+xml; charset=utf-8"
		elif path == "/bafforank-logo.png":
			if not BRAND_LOGO_FILE.is_file():
				self.send_error(404)
				return
			body, kind = BRAND_LOGO_FILE.read_bytes(), "image/png"
		elif path == "/player":
			name = parse_qs(urlparse(self.path).query).get("name", [""])[0]
			if uploaded_text is None:
				rankings = load_ranking_snapshots()
				players = rankings[-1]["players"] if rankings else []
			else:
				players = parse_data(uploaded_text)
			player = next((item for item in players if item["name"] == name), None)
			report_path = find_player_report(name)
			if player is None or report_path is None:
				self.send_error(404, "Player report not found")
				return
			report_text = report_path.read_text(encoding="utf-8-sig")
			body, kind = render_player_page(player, report_text), "text/html; charset=utf-8"
		elif path.startswith("/tournament-icons/"):
			icon_name = unquote(path[len("/tournament-icons/"):])
			if Path(icon_name).name != icon_name or Path(icon_name).suffix.casefold() != ".png":
				self.send_error(404)
				return
			icon_path = TOURNAMENT_ICON_DIR / icon_name
			if not icon_path.is_file():
				self.send_error(404)
				return
			body, kind = icon_path.read_bytes(), "image/png"
		elif path.startswith("/region-icons/"):
			icon_name = unquote(path[len("/region-icons/"):])
			if Path(icon_name).name != icon_name or Path(icon_name).suffix.casefold() != ".png":
				self.send_error(404)
				return
			icon_path = REGION_ICON_DIR / icon_name
			if not icon_path.is_file():
				self.send_error(404)
				return
			body, kind = icon_path.read_bytes(), "image/png"
		elif path.startswith("/icons/"):
			icon_name = unquote(path[len("/icons/"):])
			if Path(icon_name).name != icon_name or Path(icon_name).suffix.casefold() != ".png":
				self.send_error(404)
				return
			icon_path = CHARACTER_ICON_DIR / icon_name
			if not icon_path.is_file():
				self.send_error(404)
				return
			body, kind = icon_path.read_bytes(), "image/png"
		elif path in ("/", "/index.html"):
			body, kind = PAGE.encode(), "text/html; charset=utf-8"
		else:
			self.send_error(404)
			return
		self.send_response(200)
		self.send_header("Content-Type", kind)
		self.send_header("Content-Length", str(len(body)))
		self.send_header("Cache-Control", "no-store")
		self.end_headers()
		self.wfile.write(body)

	def do_POST(self):
		global uploaded_text
		if urlparse(self.path).path != "/upload":
			self.send_error(404)
			return
		length = min(int(self.headers.get("Content-Length", 0)), 10_000_000)
		uploaded_text = self.rfile.read(length).decode("utf-8-sig", errors="replace")
		self.send_response(200)
		self.send_header("Content-Length", "0")
		self.end_headers()


if __name__ == "__main__":
	print(f"Player Index: http://127.0.0.1:{PORT}")
	print("Load the TXT in the page if it is not beside this script.")
	if MISSING_CHARACTER_ICONS:
		print("Mapped character icons not found: " + ", ".join(MISSING_CHARACTER_ICONS))
	if MISSING_REGION_LOGOS:
		print("Mapped region logos not found: " + ", ".join(MISSING_REGION_LOGOS))
	ThreadingHTTPServer(("127.0.0.1", PORT), App).serve_forever()
