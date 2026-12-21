"""Build the static GitHub Pages site from the project data."""

import json
import re
import shutil
from html import unescape
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote

import app


ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "docs"
PLAYER_OUTPUT_DIR = OUTPUT_DIR / "players"
TOURNAMENT_OUTPUT_DIR = OUTPUT_DIR / "tournaments"


def copy_png_assets(source, destination):
	destination.mkdir(parents=True, exist_ok=True)
	for path in source.glob("*.png"):
		shutil.copy2(path, destination / path.name)


def build_index(players, profile_paths, rankings):
	page = app.PAGE
	page = page.replace('href="/bafforank-logo.png"', 'href="./bafforank-logo.png"')
	page = page.replace(
		'<label class="upload">Load rankings TXT<input id="file" type="file" accept=".txt,text/plain"></label>',
		"",
	)
	page = page.replace(
		'Use “Load rankings TXT” if your file is not beside this script.',
		"Player profiles and tournament placings are included in this archive.",
	)
	page = page.replace('src="/region-icons/', 'src="./region-icons/')
	page = page.replace('src="/icons/', 'src="./characters/')
	page = page.replace('src="/flags/', 'src="./flags/')
	page = page.replace(
		'href="/player?name=${encodeURIComponent(p.name)}"',
		'href="${esc(p.profile_url||\'#\')}"',
	)
	page = page.replace("fetch('/api/players')", "fetch('./players.json')")
	page = page.replace(
		"$('#source').textContent='Start the local server to load rankings.'",
		"$('#source').textContent='Unable to load the archived rankings.'",
	)
	page = re.sub(
		r"\n\$\('#file'\)\.onchange=async e=>\{.*?\};load\(\);",
		"\nload();",
		page,
	)

	payload = []
	for player in players:
		entry = dict(player)
		profile_path = profile_paths.get(app.report_name_key(player["name"]))
		entry["profile_url"] = f"players/{profile_path}" if profile_path else None
		payload.append(entry)
	page_data = json.dumps(
		{
			"players": payload,
			"rankings": [
				{
					**ranking,
					"players": [
						{
							**player,
							"profile_url": (
								f"players/{profile_paths[app.report_name_key(player['name'])]}"
								if app.report_name_key(player["name"]) in profile_paths
								else None
							),
						}
						for player in ranking["players"]
					],
				}
				for ranking in rankings
			],
			"source": app.FILE_NAME,
			"community_include_map": app.COMMUNITY_INCLUDE_MAP,
		},
		ensure_ascii=False,
		separators=(",", ":"),
	)
	return page, page_data


def make_profile_relative(page, profile_paths, tournament_paths):
	page = page.replace('href="/"', 'href="../index.html"')
	page = page.replace('href="/bafforank-logo.png"', 'href="../bafforank-logo.png"')
	page = page.replace('src="/bafforank-logo.png"', 'src="../bafforank-logo.png"')
	for route, directory in (
		("/tournament-icons/", "../tournament-icons/"),
		("/region-icons/", "../region-icons/"),
		("/icons/", "../characters/"),
		("/flags/", "../flags/"),
	):
		page = page.replace(f'src="{route}', f'src="{directory}')

	def replace_player_link(match):
		name = unquote(match.group(1))
		profile_path = profile_paths.get(app.report_name_key(name))
		return f'href="./{profile_path}"' if profile_path else 'href="#"'

	page = re.sub(r'href="/player\?name=([^"]*)"', replace_player_link, page)

	def replace_tournament_link(match):
		query = parse_qs(unescape(match.group(1)))
		tournament_name = query.get("name", [""])[0]
		tournament_path = tournament_paths.get(app.tournament_key(tournament_name))
		if tournament_path is None:
			raise ValueError(f"No static tournament page for {tournament_name!r}")
		href = f'../tournaments/{tournament_path}'
		player_name = query.get("player", [""])[0]
		profile_path = profile_paths.get(app.report_name_key(player_name))
		if profile_path:
			href += f'?player={quote(f"../players/{profile_path}", safe="")}'
		return f'href="{href}"'

	return re.sub(r'href="/tournament\?([^"]*)"', replace_tournament_link, page)


def make_tournament_relative(page, profile_paths):
	page = page.replace('href="/"', 'href="../index.html"')
	page = page.replace('href="/bafforank-logo.png"', 'href="../bafforank-logo.png"')
	page = page.replace('src="/bafforank-logo.png"', 'src="../bafforank-logo.png"')
	for route, directory in (
		("/tournament-icons/", "../tournament-icons/"),
		("/region-icons/", "../region-icons/"),
		("/icons/", "../characters/"),
		("/flags/", "../flags/"),
	):
		page = page.replace(f'src="{route}', f'src="{directory}')

	def replace_player_link(match):
		name = unquote(match.group(1))
		profile_path = profile_paths.get(app.report_name_key(name))
		return f'href="../players/{profile_path}"' if profile_path else 'href="#"'

	return re.sub(r'href="/player\?name=([^"]*)"', replace_player_link, page)


def build_site():
	OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
	PLAYER_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
	TOURNAMENT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

	rankings = app.load_ranking_snapshots()
	if not rankings:
		raise ValueError("No dated player ranking files were found")
	if rankings[-1]["source"] != app.FILE_NAME:
		raise ValueError(f"{app.FILE_NAME} is not the latest dated ranking")
	players = rankings[-1]["players"]

	report_paths = {}
	for path in app.REPORT_DIR.glob("*.txt"):
		report_paths.setdefault(app.report_name_key(path.stem), path)

	profile_paths = {}
	profile_players = []
	for index, player in enumerate(players, start=1):
		key = app.report_name_key(player["name"])
		report_path = report_paths.get(key)
		if report_path is None:
			continue
		profile_path = f"{index:04d}.html"
		profile_paths.setdefault(key, profile_path)
		profile_players.append((player, report_path, profile_path))

	standings = app.load_tournament_standings()
	tournament_paths = {
		key: f"{index:04d}.html"
		for index, key in enumerate(sorted(standings), start=1)
	}

	index_html, players_json = build_index(players, profile_paths, rankings)
	(OUTPUT_DIR / "index.html").write_text(index_html, encoding="utf-8")
	(OUTPUT_DIR / "players.json").write_text(players_json, encoding="utf-8")

	for player, report_path, profile_path in profile_players:
		report_text = report_path.read_text(encoding="utf-8-sig")
		page = app.render_player_page(player, report_text).decode("utf-8")
		page = make_profile_relative(page, profile_paths, tournament_paths)
		(PLAYER_OUTPUT_DIR / profile_path).write_text(page, encoding="utf-8")

	for key, event in standings.items():
		page = app.render_tournament_page(event["name"])
		if page is None:
			raise ValueError(f"Unable to render tournament standings for {event['name']}")
		page = make_tournament_relative(page.decode("utf-8"), profile_paths)
		(TOURNAMENT_OUTPUT_DIR / tournament_paths[key]).write_text(page, encoding="utf-8")

	copy_png_assets(app.CHARACTER_ICON_DIR, OUTPUT_DIR / "characters")
	copy_png_assets(app.REGION_ICON_DIR, OUTPUT_DIR / "region-icons")
	copy_png_assets(app.TOURNAMENT_ICON_DIR, OUTPUT_DIR / "tournament-icons")
	shutil.copy2(app.BRAND_LOGO_FILE, OUTPUT_DIR / app.BRAND_LOGO_FILE.name)
	(OUTPUT_DIR / "flags").mkdir(parents=True, exist_ok=True)
	for country_code in app.COUNTRY_FLAG_SVGS:
		flag = app.country_flag_svg(country_code)
		if flag is not None:
			(OUTPUT_DIR / "flags" / f"{country_code}.svg").write_text(flag, encoding="utf-8")
	(OUTPUT_DIR / ".nojekyll").touch()

	print(
		f"Built {len(players)} player entries, {len(profile_players)} profiles, "
		f"and {len(tournament_paths)} tournament pages "
		f"into {OUTPUT_DIR}"
	)


if __name__ == "__main__":
	build_site()
