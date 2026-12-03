# Täglicher Shorts-Lauf (für Claude)

Arbeitsordner `X:\Claude\shorts`. Läuft ohne Rückfragen durch. Wenn ein Schritt fehlschlägt: den Short auf `failed` setzen oder das Video überspringen und weitermachen. Am Ende kurz berichten.

Regeln: **1 Short pro Tag, öffentlich um 08:00 Uhr (Europe/Berlin)**. Auf YouTube liegen immer die **nächsten 3 Tage** schon geplant
(privat mit `publishAt`), damit der Nutzer zur Not von Hand veröffentlichen kann. Dazu 1 fertiger Reserve-Short lokal.
**Höchstens 3 neue pro Tag erstellen.** Freigabe ist automatisch (kein Nachfragen).

## 1. Einplanen (zuerst, geht schnell)
`py auto/shortqueue.py status`, dann **YouTube prüfen**, denn manche Shorts werden von Hand geplant.
`py auto/yt.py recent 15` zeigt die letzten Kanalvideos mit Sichtbarkeit, `publishAt`, Zielgruppe und Aufrufen.
Fehlt bei einem Video die Zielgruppe („speziell für Kinder“ nicht festgelegt), setzt das Skript sie auf „nein“ und gibt `FIX` aus.
Jedes `FIX` kommt in den Bericht als „Einstellungen korrigiert: <id>“.

Ein Tag ist **belegt**, wenn an ihm (Ortszeit Europe/Berlin) ein Video öffentlich wurde oder per `publishAt` geplant ist.
Für so ein Video ohne passenden `meta.json`-Eintrag: falls der Ordner bekannt ist, `py auto/shortqueue.py schedule <ordner> <tag> <id>` nachtragen
(bzw. `set <ordner> status=posted youtube_id=<id>` für schon öffentliche), sonst den Tag beim Einplanen überspringen.
- Für jeden Eintrag in `upload_now`, dessen Tag auf YouTube noch frei ist: den Short hochladen (Route unten) mit `privacyStatus` **private**,
  mit `publishAt` aus `upload_now` (siehe Route), dann `py auto/shortqueue.py schedule <ordner> <tag> <youtube_id>`.
- `today_covered` false (Lücke heute, z. B. nach einem Ausfall): den nächsten fertigen Short **sofort öffentlich** hochladen und
  `set <ordner> status=posted youtube_id=<id>`. Gibt es keinen, zuerst einen erstellen (Schritt 2) und dann posten.
- `unfilled_days` nicht leer: nach Schritt 2 für diese Tage die neuen Shorts genauso einplanen.

**Spiele (seit 03.12., Wunsch des Nutzers):** Der 3-Tage-Puffer wird **nur mit WoW Forever** gefüllt (`rotation.games` in `watchlist.json`; `unfilled_days[].game`).
**GTA 6 wird nie vorproduziert.** Grund (YouTube-weite Auswertung am 03.12.): GTA-Streamer-Clips holen Millionen, aber nur, wenn sie am selben Tag kommen.
Clip-Kanäle posten Jynxzi- oder NickEh30-Momente sofort, und unsere 3 Tage alten GTA-Shorts blieben bei 1.300–2.800 Aufrufen.
WoW-Goldfarmen sind zeitlos; dort waren wir mit 017 (45k) auf Platz 2 der Woche.
Jeder neue Short bekommt in `meta.json` das Feld `game` gesetzt (`py auto/shortqueue.py set <ordner> "game=WoW Forever"` bzw. `game=GTA 6`).

## 1c. Frischer GTA-Short für morgen (`fresh_slot`)
Nur wenn `fresh_slot.allowed` true ist (höchstens ein GTA-Short alle 2 Tage) **und** `candidates.json` (Schritt 2.1) einen GTA-6-Clip
eines großen Streamers mit `age_h` ≤ `fresh_slot.max_age_h` (24) hat, der taugt (klare Pointe, viele Aufrufe pro Stunde).
1. Den Short wie in Schritt 2 bauen (`game=GTA 6`). Der Titel benennt den Streamer und den Moment, z. B. „Jynxzi Reacts to … in GTA 6“.
2. `py auto/shortqueue.py bump <fresh_slot.day>`: Alle eingeplanten Shorts ab diesem Tag rücken auf YouTube und in `meta.json` um einen Tag nach hinten, bis zur ersten Lücke.
3. `py auto/yt.py upload <ordner> --publish-at <fresh_slot.publishAt>`, dann `py auto/shortqueue.py schedule <ordner> <fresh_slot.day> <id>`.
Kein frischer, guter GTA-Clip → nichts tun. Der WoW-Puffer bleibt dann, wie er ist; **kein** alter GTA-Clip als Ersatz.
Zählt zu `made_today` (höchstens 3). Der frische GTA-Short geht vor, falls es eng wird.

## 1b. Zahlen prüfen
`py auto/perf.py` liest die Aufrufe aller geposteten Shorts per yt-dlp, kostet also kein API-Kontingent.
Ein Short gilt als **Flop**, wenn er nach 48 h unter 100 Aufrufen liegt oder unter 10 % des Medians der anderen Shorts.
Ein Flop setzt den Creator automatisch für 30 Tage auf `cooldown` in `watchlist.json`, und `find_videos.py` überspringt ihn dann.
Hintergrund: YouTube drückt Clips großer Creators oft weg, z. B. IShowSpeed, dessen 004 nur 5 Aufrufe bekam.
Jeden neuen Flop und Cooldown im Bericht nennen. Liegt vom selben Creator schon ein Short `ready` oder `scheduled` vor, ebenfalls melden,
aber **nicht** selbst löschen; das entscheidet der Nutzer.

## 2. Puffer auffüllen
Neue Shorts erstellen, solange `need_new` > 0 bzw. `unfilled_days` nicht leer ist und `made_today` < 3.
Pro Spiel so viele, wie `need_by_game` angibt, und nur Videos zu diesem Spiel nehmen.
Für **WoW Forever** sind **Goldfarmen der Schwerpunkt** (Wunsch des Nutzers seit 01.12.), so wie bei 012 „100 Gold Per Hour“ und 013 „Farmed One Zone for a Week“.
Gesucht sind konkrete Farmen: Ort, Klasse, Gold pro Stunde, Ergebnis nach X Stunden, Tricks fürs Auktionshaus. **Weniger** „Streamer XYZ bekommt Item/Drop“-Shorts, höchstens ausnahmsweise, wenn nichts anderes taugt.
Ebenfalls gut (YouTube-weit 100–200k): **Gold-Drama und Streamer-Meinungen zum Gold**, z. B. Ziqo über Goldfarmer, Blizzard bestraft Sodapoppin wegen eines Gold-Exploits, Exploits und Bans.
Wenn `find_videos.py` zu wenig liefert, über die YouTube-Suche suchen, z. B. `https://www.youtube.com/results?search_query=WoW+Forever+gold+farm&sp=EgQIAxAB`
(auch „gold per hour“, „goldmaking“, „farm spot“). Gute Hooks sind Zahlen („100 GOLD PER HOUR“, „1,000 GOLD IN 25 HOURS“).
**Studen Albatroz** nie in Shorts verwenden (`blocked_shorts` in `watchlist.json`; in langen Videos ist er erlaubt).
**Test seit 29.11.:** Hashtags auch in den Titel, z. B. „… #WoWForever #Shorts“ bzw. „… #GTA6 #Shorts“, wie bei den beiden erfolgreichen ersten Shorts.

1. `py auto/find_videos.py` → `auto/candidates.json`, die besten zuerst (dauert ~5 min, einmal pro Lauf reicht; läuft **in jedem Lauf**, auch wenn `need_new` 0 ist, wegen `fresh_slot`). Videos mit `age_limit` 18 nur nehmen, wenn Firefox geschlossen ist.
   **Niemals** Creators aus `blocked` in `watchlist.json` (z. B. HasanAbi, IShowSpeed, xQc, TimTheTatman) nehmen, auch nicht als Gast oder Clip in einem anderen Video.
   Das gilt genauso für Creators aus `cooldown`, solange `until` noch nicht vorbei ist.
2. `py auto/shortqueue.py new <id> <url> "<creator>" <hashtag>` → neuer Ordner `NNN`.
3. `py auto/prepare.py <ordner> <url>` → `src/captions.txt` und `src/heatmap.txt` lesen.
   Keine Untertitel → `py auto/shortqueue.py skip <id>`, Ordner löschen, nächstes Video.
4. Ist heute ein Eintrag aus `priority_games` in `watchlist.json` aktiv (`from` bis `until`), haben Videos zu diesem Spiel klar Vorrang: zuerst die nehmen, nur wenn keins taugt, andere.
   **Patchnotes (z. B. PoE 2 1.0):** Reaktionen von Streamern auf Patchnotes, Nerfs und Buffs sind Top-Stoff. Die Story ist dann *eine* Änderung plus die Reaktion des Streamers darauf (Schock, Wut, Jubel).
   Im Titel die Änderung nennen, z. B. „ZIZARAN SEES THE\NMONK NERF“. Die Änderung selbst als Untertitel-Cue einblenden, wenn sie im Video nur vorgelesen wird.
   1 Story für einen 20–50-s-Short wählen: ein Moment mit Aufbau und Pointe (lustig, Wut, Schock, starke Meinung).
   **Harte Regeln** (Lehre aus 004: 1:26 lang, Balken-Layout, lahmer Einstieg → 4 Aufrufe statt >1.000):
   - **Höchstens 59 s**, Ziel 30–50 s. `make_short.py` bricht sonst ab. Lieber weniger Momente als ein langer Short.
   - **Bildschirmfüllend**: `stack` (Facecam oben, Spiel unten) oder `full` mit `center_x`, **nie `fit`** (bricht ebenfalls ab).
     Wandert die Facecam, pro Clip `facecam`/`game` überschreiben; Clips ohne Facecam (Einspieler, Vollbild) als `full`.
   - **Die ersten 2 Sekunden sind der Hook**: der lauteste/witzigste Satz oder die Pointe zuerst, keine Begrüßung, kein „today we…“.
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
   - Hashtags: `py auto/shortqueue.py tags <ordner>` füllt `tags` (Streamer + Spiel-Set + Basis-Set aus `hashtags` in `watchlist.json`, ~10–12 Stück)
     und `keywords`. Das gilt für **jedes** Video, egal zu welchem Spiel oder Thema, auch für lange Videos (dort von Hand nach demselben Muster).
     Spiele ohne eigenes Set bekommen nur ihren Namen als Hashtag. Kommt ein Spiel öfter vor, ein Set mit 4–5 Hashtags in `watchlist.json` ergänzen. Passt ein Thema, vorher `extra_tags` setzen (1–2 Wörter, z. B. `extra_tags=WoWGold`). Nicht mehr als ~12 Hashtags, sonst wirkt es wie Spam.
   - `status=ready`.

## Upload-Route (Shorts und Compilation)
Seit 01.12. direkt über das eigene Google-Projekt **yt-automation** (`auto/yt.py`, Token in `auto/yt_token.json`), **nicht mehr über Composio**.
Composio lief über ein fremdes, geteiltes Kontingent, das morgens oft leer war. Ein GitHub-Release als Zwischenschritt ist nicht mehr nötig.
1. `py auto/yt.py upload <ordner> --publish-at <publishAt>` für eingeplante Shorts (privat mit Termin),
   `--public` nur für den Notfall „heute sofort“ und die Compilation. Ohne Option: privat.
   Das Skript nimmt `yt_title`, `description`, `tags` (die Hashtags als letzte Zeile der Beschreibung) und `keywords` (API-Tags) aus `meta.json`, setzt Kategorie 20,
   setzt **immer** „nicht speziell für Kinder“, prüft danach, was YouTube gespeichert hat, und korrigiert es einmal.
   Lange Videos und die Compilation: im Ordner eine `meta.json` mit denselben Feldern anlegen und `--file <video.mp4>` mitgeben.
   Die letzte Ausgabezeile ist JSON mit `"ok": true`. Bei `ok` false oder Exit-Code ≠ 0 kommt das Problem ganz oben in den Bericht.
2. Sichtbarkeit später ändern: `py auto/yt.py status <id> --publish-at <ISO> | --public | --private`.
3. Meldet das Skript „no valid token“ oder „signed in as channel …“ (falscher Kanal): **nicht** auf Composio ausweichen.
   Sofort eine `PushNotification` an den Nutzer schicken (über ToolSearch `select:PushNotification` laden), dass er `py auto/yt.py auth` ausführen muss.
   Die noch freien Tage mit Ordner nennen. Danach mit Schritt 2 (neue Shorts erstellen) weitermachen. Im Bericht steht das Problem ganz oben.
4. `quotaExceeded`: nicht wiederholen, den Short `ready` lassen und im Bericht melden (Kontingent: 10.000 Einheiten pro Tag, setzt sich um 09:00 Uhr zurück).
   Ein Upload kostet etwa 1.600 Einheiten, `recent` etwa 5. Durch den 3-Tage-Vorlauf ist ein ausgefallener Tag kein Problem; der nächste Lauf holt es nach.
