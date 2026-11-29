# Täglicher Lauf: Shorts + WoW-Tagesvideo + PoE-2-Build-Video (für Claude)

Arbeitsordner `X:\Claude\shorts`. Läuft ohne Rückfragen durch. Wenn ein Schritt fehlschlägt: den Short auf `failed` setzen oder das Video überspringen und weitermachen. Am Ende kurz berichten.

Regeln: **1 Short pro Tag veröffentlichen**, **höchstens 3 neue pro Tag erstellen**, Puffer = 3 fertige Shorts.
Freigabe ist automatisch (sofort öffentlich).

## 1. Posten (zuerst, geht schnell)
`py auto/shortqueue.py status`, dann **YouTube prüfen**, denn manche Shorts werden von Hand geplant.
In der Composio-Workbench:

```python
r,_=proxy_execute("GET","/channels","youtube",query_params={"part":"contentDetails","mine":"true"})
up=r["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
r,_=proxy_execute("GET","/playlistItems","youtube",query_params={"part":"contentDetails","playlistId":up,"maxResults":"10"})
ids=",".join(i["contentDetails"]["videoId"] for i in r["items"])
r,_=proxy_execute("GET","/videos","youtube",query_params={"part":"snippet,status","id":ids})
for v in r["items"]: print(v["id"],v["status"]["privacyStatus"],v["status"].get("publishAt"),v["snippet"]["publishedAt"],v["snippet"]["title"])
```

Der Tag ist **belegt**, wenn ein Video heute (Ortszeit Europe/Berlin) öffentlich wurde oder per `publishAt` für heute geplant ist.
Für so ein Video ohne `meta.json`-Eintrag wird dieser nachgetragen, falls der Ordner bekannt ist.
- Wenn der Tag nicht belegt ist, `posted_today` false ist und `due` nicht leer ist: den **ersten** Short aus `due` hochladen (Shorts mit festem `publish_on` kommen an ihrem Tag dran, sonst der älteste) (Route siehe unten).
  Danach `py auto/shortqueue.py set <ordner> status=posted youtube_id=<id>`.

## 2. Puffer auffüllen
Neue Shorts erstellen, solange `ready` < 3 und `made_today` < 3:

1. `py auto/find_videos.py` → `auto/candidates.json`, die besten zuerst (dauert ~5 min, einmal pro Lauf reicht). Videos mit `age_limit` 18 nur nehmen, wenn Firefox geschlossen ist.
   **Kandidaten mit `"no_shorts": true` (WoW) nie für Shorts nehmen**, die gehören ins Tagesvideo (Schritt 3).
   PoE-2-Kandidaten (`"daily": "PoE2"`) dürfen Shorts werden *und* ins Build-Video (Schritt 4), aber nicht derselbe Ausschnitt.
2. `py auto/shortqueue.py new <id> <url> "<creator>" <hashtag>` → neuer Ordner `NNN`.
3. `py auto/prepare.py <ordner> <url>` → `src/captions.txt` und `src/heatmap.txt` lesen.
   Keine Untertitel → `py auto/shortqueue.py skip <id>`, Ordner löschen, nächstes Video.
4. Ist heute ein Eintrag aus `priority_games` in `watchlist.json` aktiv (`from` bis `until`), haben Videos zu diesem Spiel klar Vorrang: zuerst die nehmen, nur wenn keins taugt, andere.
   **Patchnotes (z. B. PoE 2 1.0):** Reaktionen von Streamern auf Patchnotes, Nerfs und Buffs sind Top-Stoff. Die Story ist dann *eine* Änderung plus die Reaktion des Streamers darauf (Schock, Wut, Jubel).
   Im Titel die Änderung nennen, z. B. „ZIZARAN SEES THE\NMONK NERF“. Die Änderung selbst als Untertitel-Cue einblenden, wenn sie im Video nur vorgelesen wird.
   1 Story für einen 20–50-s-Short wählen: ein Moment mit Aufbau und Pointe (lustig, Wut, Schock, starke Meinung).
   Heatmap-Spitzen haben Vorrang. Je 3–8 Fenster mit ~2 s Puffer.
   Taugt nichts → `skip`, Ordner löschen, nächstes Video.
5. `py auto/cut.py <ordner> <url> a-b c-d ...` (Sekunden im Quellvideo).
6. `src/seg_*.jpg` ansehen und in `short.json` folgende Felder setzen:
   - `layout.facecam` und `layout.game` als [x, y, b, h] im 1920×1080-Bild. Ohne Facecam: `"layout": "full"` mit `center_x` oder `"fit"` pro Clip.
   - Clips auf die Sätze trimmen (Wortzeiten in `seg_*.words.json`).
   - `title` als Hook in GROSSBUCHSTABEN, mit `\\N` für den Umbruch.
   - `fixes` für falsch erkannte Namen.
   - `creator` steht schon drin. Der Name wird 5 s eingeblendet, bei jedem Creator-Wechsel erneut.
   - **Nur bei Path of Exile (1 oder 2):** `py auto/build_info.py <ordner>` liest den PoB-Link aus der Videobeschreibung (pobb.in, maxroll, pastebin) und schreibt `build.json`.
     Hat das geklappt, kommt `overlay` als `info` in `short.json`. Das ist eine gelbe Box ab Sekunde 5 für 6 s, z. B. „JUGGERNAUT · STATIC STRIKE / 8.4M DPS · 5.8K LIFE“.
     Prüfen, ob `skill` zum Video passt. PoB merkt sich manchmal die falsche Hauptgruppe; dann den Text von Hand korrigieren.
     Steht kein Link in der Beschreibung, aber einer ist im Video zu sehen, kann er als 2. Argument mitgegeben werden. Ohne Build gibt es keine Box (Exit-Code 1 ist dann okay).
     Für Details zum Build (z. B. „der Trick dabei“) kann der MCP-Server `poe2-optimizer` Gems und Mechaniken erklären, aber nur für PoE 2.
7. `py make_short.py <ordner>`, dann 2–3 Frames aus `short.mp4` prüfen: Facecam- und Game-Crop, Untertitel, Titel, Creator-Name.
8. Diese Felder in `meta.json` setzen (`shortqueue.py set` oder direkt editieren):
   - `yt_title` (≤ 70 Zeichen, Englisch, mit Hook).
   - `description`: 1–2 Sätze, dazu `Source: <source_url>` und `Credit: <creator>`. Wenn es eine `build.json` gibt, außerdem `Build: <source>`.
   - `tags`: immer #<hashtag> #<Spiel> #Reaction, dazu #Shorts.
   - `status=ready`.

## 3. WoW-Tagesvideo (~10 min, 16:9)
WoW gibt es **nicht mehr als Short**, sondern täglich als ein normales Video mit allem, was es zu WoW Neues gibt.
Ist heute schon ein Ordner `daily/<JJJJ-MM-TT>/` mit `"youtube_id"` in `plan.json` da, diesen Schritt überspringen.

1. Aus `auto/candidates.json` alle Einträge mit `"daily": "WoW"` nehmen (Liste aus Schritt 2 wiederverwenden).
   Unter 3 brauchbaren Videos: abbrechen und berichten.
2. Pro Video `py auto/prepare.py daily/<datum>/v<N> <url>` → `captions.txt` und `heatmap.txt` lesen.
3. Pro Video 1–2 Ausschnitte von **60–150 s** wählen, sodass es zusammen **9–12 min** werden.
   Bevorzugt: News/Patch-Infos, World-First-Kills, PvP-Highlights, starke Reaktionen, lustige Momente. Heatmap-Spitzen haben Vorrang.
   Jeder Ausschnitt muss für sich verständlich sein (Anfang und Pointe drin). Höchstens 3 Ausschnitte pro Creator.
   Reihenfolge: stärkster Ausschnitt zuerst, dann abwechselnd die Creator.
4. `daily/<datum>/plan.json` schreiben:
   `{"clips": [{"id": "<video id>", "url": "...", "creator": "...", "start": 120, "end": 230, "label": "Kurzer Titel, Englisch"}]}`
5. `py auto/compile_daily.py daily/<datum>` → `video.mp4`, `chapters.txt`, `credits.txt`. 3 Frames prüfen (Bild füllt 16:9, Name + Label unten links).
6. Hochladen über die Upload-Route (Release-Tag `tmp-wow-<datum>`) als **normales Video**, nicht als Short.
   - Titel (≤ 70 Zeichen, Englisch), stärkster Moment vorne, z. B. „Asmongold LOSES IT Over the New Raid – WoW Daily #N“.
   - Beschreibung: 1–2 Sätze, dann `chapters.txt`, dann „Credits:“ + `credits.txt`, dann „New WoW recap every day – subscribe!“.
   - Tags: alle Creator, #WorldofWarcraft #WoW #Warcraft.
   - Danach `"youtube_id"` und `"yt_title"` in `plan.json` eintragen.

## 4. PoE-2-Build-Übersicht (täglich ab Launch 11.12.2026, ~10 min, 16:9)
Nur wenn `PoE2` in `daily_videos` heute aktiv ist (`from`–`until`). Ablauf wie Schritt 3, Ordner `daily/<datum>-poe2/`, mit diesen Unterschieden:

1. Kandidaten mit `"daily": "PoE2"`, bevorzugt Build-Guides und Showcases mit PoB-Link in der Beschreibung.
2. Pro Video nach `prepare.py` auch `py auto/build_info.py daily/<datum>-poe2/v<N>`. Ohne lesbaren Build: Video nur nehmen, wenn der Build im Ausschnitt klar erklärt wird.
3. **Ein Build pro Ausschnitt, 4–6 Builds**, je 90–150 s: Streamer zeigt den Build in Aktion bzw. erklärt Kern-Skill und Trick dabei.
   Kein Build doppelt (gleiche Klasse + Skill), auch nicht aus den letzten 3 Tagesvideos.
4. In `plan.json` pro Clip `"info"` = Overlay-Zeile aus `build.json` (z. B. `"JUGGERNAUT · STATIC STRIKE\\N8.4M DPS · 5.8K LIFE"`), `label` = Build-Name.
   Skill prüfen wie bei den Shorts; `poe2-optimizer` darf Mechaniken erklären, wenn die Daten aktuell sind (siehe WEEKLY.md).
5. Upload wie Schritt 3 (Release-Tag `tmp-poe2-<datum>`):
   - Titel z. B. „5 Best PoE 2 Builds Today – Juggernaut Static Strike & More (Day N)“ (≤ 70 Zeichen).
   - Beschreibung: 1–2 Sätze, Kapitel, dann pro Build „<Label>: <PoB-Link aus build.json> (<Creator>)“, Credits, „New PoE 2 build overview every day – subscribe!“.
   - Tags: alle Creator, #PathofExile2 #PoE2 #PoE2Builds.

## Upload-Route (Shorts und Compilation)
1. `gh release create tmp-short-NNN <mp4> --repo delroy77/Ideen --prerelease --title tmp --notes tmp`
2. Composio-Workbench: Asset herunterladen, `upload_local_file` → s3key. **Sofort** `gh release delete tmp-short-NNN --repo delroy77/Ideen --yes --cleanup-tag`.
3. `YOUTUBE_MULTIPART_UPLOAD_VIDEO` (Account `youtube_podley-divine` = Kanal **Delroy**, nicht „Mein Kanal“). Kategorie 20, `privacyStatus` public.
   Den Titel nehmen. Die Beschreibung bekommt die Hashtags am Ende. **Nicht** `YOUTUBE_UPLOAD_VIDEO` verwenden.
4. Danach `uploadStatus` prüfen (`processed`).
