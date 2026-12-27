# Bafforank Archive

Static player-ranking and tournament-results site, published with GitHub Pages.

## Local preview

Requirements: Python 3; no third-party packages are needed.

```powershell
py build_site.py
py -m http.server 8000 --directory docs
```

Open <http://127.0.0.1:8000>. The `docs/` folder is generated locally and is
not committed; GitHub Actions builds and deploys it automatically on pushes to
`main`. The build includes player profiles and linked tournament standings
pages, with player names linking back to available profiles.
Player profiles also include each matching historical placement from
`progetto modifica psd/prev ranking.txt`, including honorable mentions.
The homepage keeps dated `player_rankings DD MM YYYY.txt` snapshots (including
labeled editions such as `FINE SEASON`), lets visitors switch between them, and
shows movement against the preceding snapshot; the earliest available ranking
has no movement indicators.
Player profiles also link to placements from the two final-season tournament
standings when those events are not yet included in the player reports. Their
participant counts are included in the final-season tournament totals without
changing earlier ranking snapshots.
Tournament CSVs in matrix form use their listed player order for placements,
with played matches counted from non-zero head-to-head results.
The Bafforank logo is used in the home and player headers and as the site
favicon; its source image is `bafforank-logo.png`.

## GitHub Pages

In the repository settings, set **Pages → Build and deployment → Source** to
**GitHub Actions**. The workflow in `.github/workflows/pages.yml` builds the
static pages from the rankings, historical rankings, player reports, standings,
and image assets.
