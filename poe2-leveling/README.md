# PoE 2 Leveling-Guide aus PoB

## Konzept
Ein Script, das aus einem beliebigen Path-of-Building-Build (PoE 2) automatisch einen Leveling-Guide bis Maps baut: Passiv-Reihenfolge, Gems pro Akt, Ascendancy-Reihenfolge, interaktiver Skillbaum mit Pfad und ein PoB-Code mit einem Baum pro Akt.

## Zielsetzung
Endgame-Builds zeigen nur den fertigen Baum. Beim Leveln fehlt: welche Nodes zuerst, wann welcher Gem verfügbar ist, wann welche Trial. Das Script rechnet das aus den PoB-Daten aus, statt es pro Build von Hand zu schreiben.

## Nutzung
```
py leveling.py <build> [--lang de|en] [--out DIR] [--helpers 4] [--order "Notable A,Notable B"] [--tree-version 0_5] [--title "..."]
```
`<build>` darf sein: pobb.in-, pobarchives.com-, maxroll- oder pastebin-Link, roher PoB-Code oder eine .xml/.txt-Datei.

Ausgabe in `out/<build-name>/`:
- `guide.html` + `treedata.json`: Seite mit Routenband, Skillbaum-Viewer (Schieberegler nach Punkten), Phasen, Tabelle, Gear. Braucht einen Webserver wegen `fetch('treedata.json')`, z. B. `py -m http.server -d out`.
- `pob_leveling.txt`: PoB-Code mit einem Spec pro Akt plus Original-Endbaum.
- `summary.json`: alle Daten maschinenlesbar.

## Funktionsweise
- Baum, Gems (`Gems.lua`) und Questbelohnungen (`QuestRewards.lua`) kommen direkt aus dem PoB-PoE2-Repo (gecacht in `cache/`).
- Route: Dijkstra über den Hauptbaum (Build-Nodes billiger), greedy nach Wert/Kosten der Notables. Bewertung über Keywords aus Hauptskill-Tags und Waffe.
- Helfer-Notables (H) nahe am Start, die zum Skill passen, kommen dazu und sind zum Umskillen gedacht.
- Notables, die nur über Jewels (From Nothing o. ä.) erreichbar sind, werden gelistet, aber nicht geroutet.
- Punkte ≈ Level − 1 + Waffenset-Punkte aus Quests (+2 pro Quest, beim Leveln mit einer Waffe wie normale Punkte).
- Gem-Verfügbarkeit über die Uncut-Drop-Tabelle aus `config.json`, Spirit aus Quests.

## Pflege nach Patches
- Neuer Baum: Die Baumversion kommt aus dem Build selbst (`treeVersion` im PoB), mit `--tree-version` überschreibbar. Nach einem PoB-Update `cache/` löschen, damit Baum, Gems und Quests neu geladen werden.
- `config.json`: Akt-Levelbereiche (1.0 hat 6 Akte), Trial-Level, Uncut-Drop-Tabelle.
- `strings.json`: Texte DE/EN.

## Notizen / offene Punkte
- PoB-Code wurde bisher nur auf gültiges XML geprüft, nicht in PoB selbst geöffnet.
- Gear-Timing (wann welches Unique) ist nicht automatisch; der Guide zeigt nur das Endgame-Gear.
- Bewertung der Notables ist heuristisch; mit `--order` lässt sich die Reihenfolge erzwingen.

## Status
- [x] Idee gesammelt
- [x] Konzept ausgearbeitet
- [x] Erste Bewertung
- [x] Prototyp (getestet mit pobarchives NbjmJpRk, Witchhunter)
- [ ] Bereit für eigenes Repository
