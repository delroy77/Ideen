# Wöchentliche Compilation (für Claude)

Arbeitsordner `X:\Claude\shorts`. Läuft ohne Rückfragen. Ziel: lange Videos bringen Abos.

1. `py auto/shortqueue.py week` → veröffentlichte Shorts der letzten 7 Tage.
   Bei weniger als 3: abbrechen und das berichten.
2. `py auto/compile_week.py weekly/<JJJJ-MM-TT> <ordner1> <ordner2> ...` in Posting-Reihenfolge.
   Beste/stärkste Short zuerst ist auch ok.
3. 2 Frames prüfen: Short mittig, Creator-Name sichtbar, „SUBSCRIBE“-Hinweis rechts.
4. Hochladen über die Upload-Route aus `DAILY.md`: `meta.json` im Compilation-Ordner anlegen, dann `py auto/yt.py upload <ordner> --file <video.mp4> --public`. Als **normales Video**, nicht als Short.
   - Titel, z. B. „Best Streamer Moments of the Week #N – Kai Cenat, Asmongold …“ (≤ 70 Zeichen).
   - Beschreibung: 1–2 Sätze, dann `chapters.txt` (Kapitel), Credits mit allen Quell-URLs aus den `meta.json`, dann „Subscribe for a new clip every day“.
   - Hashtags (letzte Zeile der Beschreibung, ~10–12 Stück): die größten Creator, die Spiele mit den Sets aus `hashtags` in `watchlist.json`, dazu #Compilation #Reaction #Gaming #Twitch #StreamerMoments.
     Das API-Feld `tags` bekommt dieselben Wörter plus die Namen lesbar („GTA 6“, „Kai Cenat“). Diese Regel gilt für jedes Video auf dem Kanal, egal zu welchem Thema.
4b. **Thumbnail (Pflicht für jedes lange Video, seit 03.12. Wunsch des Nutzers; Shorts vorerst nicht):** `thumb.json` im Ordner anlegen, `py auto/thumbnail.py <ordner>`,
   dann `thumbnail.jpg` und `thumbnail_small.jpg` ansehen (Handygröße: muss lesbar sein), danach `py auto/yt.py thumb <id> <ordner>/thumbnail.jpg` (kostet 50 Einheiten).
   Regeln: höchstens ~4 Wörter in Impact, eine Zahl oder ein Schlagwort als goldener Ring (`badge`, z. B. „60“, „100G“, „#5“), Spielname als `tag`.
   Hintergrund ist ein farbiges Spielbild ohne Facecam. Mit `zoom`/`focus` so zuschneiden, dass keine UI-Leisten zu sehen sind. Keine Gesichter anderer Creator.
   Vorlage: `longform/wowf-lvl60/thumb.json` (Ring „60“ + „NOW / WHAT?“). Für die Wochen-Compilation z. B. Ring „#N“ + „BEST OF / THE WEEK“.
5. Danach in jeder `meta.json` der verwendeten Shorts `compilation=<datum>` setzen (`py auto/shortqueue.py set <ordner> compilation=<datum>`).
6. **Trends auffrischen** (auch wenn die Compilation ausfällt): per Websuche (z. B. Twitch-/YouTube-Gaming-Charts der Woche) die 5–8 meistgestreamten bzw. viralsten Spiele bestimmen und `trending_games` in `auto/watchlist.json` ersetzen. `pinned_games` und `priority_games` NICHT ändern. Große englische Streamer (≥ 1 Mio. Abos), die diese Woche viral gingen und noch fehlen, in `channels` aufnehmen (Handle vorher mit `py -m yt_dlp --flat-playlist -I 1:1 --print title <url>` prüfen). Im Bericht nennen, was sich geändert hat.
7. **poe2-mcp aktuell halten** (wichtig ab PoE 2 1.0, Launch am 11.12.2026): `py -m pip install --upgrade poe2-mcp`.
   Danach mit den Tools `check_for_updates` und `check_tree_freshness` des MCP-Servers `poe2-optimizer` prüfen, ob die Spieldaten zum aktuellen Patch passen.
   Das Ergebnis steht im Bericht. Wenn die Daten veraltet sind, gilt der Hinweis: `poe2-optimizer` nur für Builds nutzen, nicht für Mechaniken.
   Neue Version installiert? Dann wirkt sie erst in der nächsten Session.
