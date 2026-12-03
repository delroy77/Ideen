# Shorts-Automation für YouTube mit Claude: komplette Einrichtung

Diese Anleitung beginnt bei einem Rechner ohne Claude. Am Ende läuft dort eine Automation, die jeden Tag aus Streamer-Videos YouTube Shorts schneidet und untertitelt.
Die Shorts werden 3 Tage im Voraus geplant und jeden Tag um 08:00 Uhr veröffentlicht. Sonntags wird aus den Shorts der Woche ein langes Compilation-Video hochgeladen.

Platzhalter in dieser Anleitung:
- `<projekt>` ist der Ordner, in dem der Code liegt (darin der Unterordner `shorts/`).
- `<kanal>` ist der Name des eigenen YouTube-Kanals.
- `<kanal-id>` ist die ID des Kanals (`UC…`, zu finden unter YouTube Studio → Einstellungen → Kanal → Erweitert).

Die Anleitung ist für Windows geschrieben. Unter macOS oder Linux funktioniert alles genauso, nur heißt `py` dort `python3`.

---

## Übersicht

| Teil | Nötig? |
|---|---|
| Claude (Abo) + Desktop-App | **ja** |
| Python, ffmpeg, Node.js, Firefox | **ja** |
| Python-Pakete | **ja** |
| Google-Cloud-Projekt mit YouTube Data API | **ja** |
| Code (`shorts/`) + Konfiguration | **ja** |
| 2 geplante Aufgaben in Claude | **ja** |
| Skills (yt-*, Social-Media, ponytail …) | optional, nur für Handarbeit |
| Plugins (claude-mem, GitHub …) | optional |
| MCP-Server `poe2-optimizer` | optional, nur für Path-of-Exile-2-Shorts |

---

## 1. Claude installieren

1. Ein Claude-Abo mit Claude Code abschließen (Pro oder Max): https://claude.com/pricing
2. Die Claude-Desktop-App installieren: https://claude.com/download
3. Anmelden und den **Code**-Tab öffnen. Dort laufen die geplanten Aufgaben.
4. Optional die Claude-Code-CLI für das Terminal: https://docs.claude.com/en/docs/claude-code/setup
   ```powershell
   npm install -g @anthropic-ai/claude-code
   ```
5. In der App den Projektordner `<projekt>` als Arbeitsordner öffnen.

Doku zu Claude Code: https://docs.claude.com/en/docs/claude-code/overview

---

## 2. Programme installieren

| Programm | Link | Wofür |
|---|---|---|
| **Python 3.12+** (mit dem Launcher `py`) | https://www.python.org/downloads/ | alle Skripte |
| **ffmpeg + ffprobe** (der „full build“) | https://www.gyan.dev/ffmpeg/builds/ (Windows) · https://ffmpeg.org/download.html | Schneiden, Rendern, Untertitel |
| **Node.js LTS** | https://nodejs.org/ | JavaScript-Runtime für yt-dlp |
| **Firefox** | https://www.mozilla.org/firefox/ | Cookies für altersbeschränkte Videos |
| **Git** | https://git-scm.com/downloads | Code holen, Versionen |
| GitHub CLI (optional) | https://cli.github.com/ | – |

Unter Windows bekommt man vieles auch per `winget`:
```powershell
winget install Python.Python.3.13 Gyan.FFmpeg OpenJS.NodeJS.LTS Mozilla.Firefox Git.Git
```

Danach ein **neues** Terminal öffnen und prüfen:
```powershell
py --version; ffmpeg -version; node --version
```

Damit yt-dlp altersbeschränkte Videos laden kann, muss man in Firefox (normales Fenster, kein privates) bei YouTube angemeldet sein. Beim Download muss Firefox geschlossen sein.

---

## 3. Python-Pakete

```powershell
py -m pip install "yt-dlp[default]" faster-whisper numpy tzdata google-api-python-client google-auth google-auth-oauthlib google-auth-httplib2
```

| Paket | Quelle | Hinweis |
|---|---|---|
| yt-dlp | https://github.com/yt-dlp/yt-dlp | `[default]` installiert `yt-dlp-ejs` mit, ohne das scheitert YouTube an der JS-Challenge (https://github.com/yt-dlp/yt-dlp/wiki/EJS) |
| faster-whisper | https://github.com/SYSTRAN/faster-whisper | Modell `small` auf der CPU, wird beim ersten Lauf heruntergeladen |
| google-api-python-client und google-auth-oauthlib | https://github.com/googleapis/google-api-python-client | YouTube-Upload |
| tzdata | https://pypi.org/project/tzdata/ | unter Windows nötig für die Zeitzone Europe/Berlin |

yt-dlp regelmäßig aktualisieren, weil YouTube oft etwas ändert:
```powershell
py -m pip install -U "yt-dlp[default]"
```

---

## 4. YouTube-Zugang über ein eigenes Google-Cloud-Projekt

Hochgeladen wird direkt über die **YouTube Data API v3**, mit einem eigenen Projekt und eigenem Kontingent.

1. Ein Projekt anlegen: https://console.cloud.google.com/projectcreate
2. Die API aktivieren: https://console.cloud.google.com/apis/library/youtube.googleapis.com
3. Den OAuth-Zustimmungsbildschirm einrichten: https://console.cloud.google.com/auth/overview
   - Typ **Extern** wählen und das eigene Google-Konto als Testnutzer eintragen.
   - Danach die App auf **„In Produktion“** stellen. Im Testmodus läuft der Token nach 7 Tagen ab.
4. Eine OAuth-Client-ID anlegen: https://console.cloud.google.com/auth/clients
   - Typ **Desktop-App** wählen.
   - Die JSON-Datei herunterladen und als `shorts/auto/client_secret.json` speichern.
5. In `shorts/auto/yt.py` die Zeile `CHANNEL = "<kanal-id>"` auf den eigenen Kanal setzen. Das Skript lehnt jeden anderen Kanal ab, damit nichts aus Versehen auf dem falschen Kanal landet.
6. Einmal anmelden:
   ```powershell
   cd <projekt>\shorts
   ```
   ```powershell
   py auto/yt.py auth
   ```
   Im Browser das Google-Konto und **den richtigen Kanal** wählen. Der Token wird in `shorts/auto/yt_token.json` gespeichert.
7. Test:
   ```powershell
   py auto/yt.py recent 5
   ```

**Kontingent:** 10.000 Einheiten pro Tag. Es setzt sich um Mitternacht Pazifikzeit zurück (09:00 Uhr deutscher Zeit). Ein Upload kostet etwa 1.600 Einheiten.
Doku: https://developers.google.com/youtube/v3/getting-started#quota · Upload: https://developers.google.com/youtube/v3/docs/videos/insert

`client_secret*.json` und `yt_token.json` stehen in `.gitignore`. **Niemals committen oder weitergeben.**

---

## 5. Code und Konfiguration

Den Ordner `shorts/` in `<projekt>` legen (aus dem Repository klonen oder kopieren).

| Datei | Aufgabe |
|---|---|
| `make_short.py` | rendert `short.mp4` (9:16) aus `short.json`: Layout, Untertitel Wort für Wort, Hook-Titel, Creator-Name. Lehnt Videos über 59 s und das Layout `fit` ab |
| `transcribe.py` | Wort-Zeitstempel mit faster-whisper |
| `split_sources.py` | schneidet lange Streams vorab in kurze Segmente |
| `auto/common.py` | gemeinsame Einstellungen: yt-dlp-Aufruf (`--js-runtimes node`) und Firefox-Cookies |
| `auto/watchlist.json` | **zentrale Konfiguration**, siehe unten |
| `auto/find_videos.py` | sucht neue Kandidaten und schreibt `auto/candidates.json` |
| `auto/prepare.py` | lädt nur Untertitel und Heatmap („Meistgesehen“), ohne das Video |
| `auto/cut.py` | lädt nur die gewählten Ausschnitte, transkribiert sie und legt `short.json` an |
| `auto/shortqueue.py` | Warteschlange (draft → ready → scheduled → posted). Unterbefehle: `status`, `new`, `set`, `tags`, `schedule`, `bump`, `skip`, `week` |
| `auto/yt.py` | YouTube-API: `auth`, `upload`, `status`, `recent`, `comments` |
| `auto/perf.py` | liest die Aufrufe per yt-dlp (kostet kein Kontingent). Bei einem Flop bekommt der Creator 30 Tage `cooldown` |
| `auto/compile_week.py` | Wochen-Compilation in 16:9 mit Kapiteln |
| `auto/compile_long.py` | lange Themen-Compilations (`longform/…`) |
| `auto/build_info.py` | nur Path of Exile: liest den PoB-Link aus der Beschreibung und erzeugt eine Build-Box |
| `auto/DAILY.md` | **Anweisungen für Claude** zum täglichen Lauf, mit allen Regeln |
| `auto/WEEKLY.md` | **Anweisungen für Claude** zum Wochenlauf |

Pro Short entsteht ein Ordner `NNN/` mit `short.json` (Schnitt), `meta.json` (Titel, Beschreibung, Tags, Status, YouTube-ID, Spiel) und `src/` (Downloads, nicht im Git).

### `auto/watchlist.json` anpassen

| Feld | Inhalt |
|---|---|
| `channels` | YouTube-Kanäle (Handles), die beobachtet werden |
| `blocked` / `blocked_shorts` | Creators, die nie bzw. nie in Shorts verwendet werden |
| `cooldown` | wird von `perf.py` gefüllt (Creator mit Flop, 30 Tage) |
| `priority_games`, `pinned_games`, `trending_games` | Spiele mit Vorrang (`trending_games` frischt der Wochenlauf auf) |
| `rotation` | welche Spiele den 3-Tage-Puffer füllen; dazu ein „Frisch-Slot“ für tagesaktuelle Clips |
| `hashtags` | Hashtag-Sets pro Spiel und ein Basis-Set (~10–12 Hashtags pro Video) |
| `max_age_days`, `min_minutes`, `per_channel`, `min_followers`, `search_results` | Suchgrenzen |

In `auto/DAILY.md` und `auto/WEEKLY.md` die Spiele, Themen und Beispiele an den eigenen Kanal anpassen. Dort steht auch, *wie* Claude Clips auswählt.

Bevor die Automation läuft, einmal von Hand testen:
```powershell
py auto/shortqueue.py status
```
```powershell
py auto/find_videos.py
```

---

## 6. Geplante Aufgaben in Claude

In der Desktop-App: **Code-Tab → Scheduled Tasks → New task**. Als Ordner `<projekt>` wählen. Den Berechtigungsmodus so einstellen, dass `py`- und `ffmpeg`-Befehle ohne Rückfrage laufen (z. B. Auto-Modus). Sonst bleibt der Lauf an der ersten Rückfrage hängen.
Doku: https://docs.claude.com/en/docs/claude-code/overview

**Der Rechner und die App müssen zur geplanten Zeit laufen.** Verpasste Läufe holt die App nach, sobald sie wieder läuft.

### Aufgabe 1: täglich um 20:00 (`0 20 * * *`)

Titel: „Shorts: täglich posten + Puffer füllen“. Prompt:

```text
Daily YouTube Shorts run. Working directory <projekt>\shorts. Read <projekt>\shorts\auto\DAILY.md and follow it exactly, without asking questions: first make sure the next 3 days each have one short uploaded to YouTube as private with publishAt 08:00 Europe/Berlin (`py auto/shortqueue.py status` lists what to upload and the exact publishAt), also check every recent channel video's settings and fix any whose audience ("made for kids") is not explicitly set to No (DAILY.md step 1), then run `py auto/perf.py` (views of posted shorts; a flop puts that creator on a 30-day cooldown), then run `py auto/find_videos.py` (every run) and create new shorts for the games in `need_by_game` / `unfilled_days[].game` until `need_new` is 0 (at most 3 new per day), and schedule any still-unfilled days. Approval is automatic. Upload only to the YouTube channel "<kanal>" via `py auto/yt.py` (it refuses any other channel). Subtitles stay in the original spoken language. Every short must show the content creator's name for 5 seconds (the "creator" field in short.json). If something fails, mark that short failed or skip that video and continue; on a YouTube quotaExceeded error stop uploading and report it. Uploading is the most important part of the run: if any upload step is blocked (permission check, "no valid token", wrong channel), retry that exact command once, and if it is still blocked, immediately send a PushNotification to the user (load it via ToolSearch "select:PushNotification") naming the blocked command (for a token problem: "run py auto/yt.py auth") and which days are not scheduled yet, then continue with creating shorts. Put that problem at the very top of the report. Finish with a short German report: what was scheduled for which day (title + YouTube link), what was created, how many days ahead are covered, views of the recent shorts, any new flop/cooldown, and any problems.
```

### Aufgabe 2: sonntags um 21:00 (`0 21 * * 0`)

Titel: „Shorts: Wochen-Compilation“. Prompt:

```text
Weekly compilation run. Working directory <projekt>\shorts. Read <projekt>\shorts\auto\WEEKLY.md and follow it exactly, without asking questions: combine all shorts posted in the last 7 days into one 16:9 long video with py auto/compile_week.py, check frames, and upload it as a normal (non-Shorts) public video to the YouTube channel "<kanal>" with `py auto/yt.py upload <folder> --file <video.mp4> --public` (see the upload route in auto/DAILY.md), with chapters, credits to every source video, and a subscribe call. Then mark the used shorts with compilation=<date>. If fewer than 3 shorts were posted this week, skip and say so. Finish with a short German report including the YouTube link.
```

Danach jede Aufgabe einmal mit **Run now** testen und im Bericht und in YouTube Studio prüfen, ob die nächsten 3 Tage eingeplant sind.

### Claude-Tools, die die Läufe nutzen

Diese Tools sind in Claude Code eingebaut und brauchen keine Installation:

| Tool | Wofür |
|---|---|
| Bash / PowerShell | alle `py`- und `ffmpeg`-Aufrufe |
| Read | Untertitel und Heatmap lesen, **Frames ansehen** (Crop, Untertitel, Titel prüfen) |
| Edit / Write | `short.json` und `meta.json` bearbeiten |
| ToolSearch + PushNotification | Push aufs Handy, wenn ein Upload blockiert ist |
| WebSearch | wöchentlich: Trend-Spiele bestimmen |

---

## 7. Regeln, die eingebaut sind

Diese Regeln stehen in `DAILY.md` und `watchlist.json` und werden zum Teil vom Code erzwungen:

- **1 Short pro Tag, öffentlich um 08:00 Uhr.** Auf YouTube sind immer die nächsten 3 Tage privat mit `publishAt` geplant, dazu 1 Reserve-Short lokal. Fällt ein Lauf aus, bleibt nichts liegen.
- Höchstens 3 neue Shorts pro Lauf. Es gibt keine manuelle Freigabe.
- **Format:** höchstens 59 s (Ziel 30–50 s), bildschirmfüllend (Facecam oben und Spiel unten, oder Vollbild-Crop, nie mit Balken), die ersten 2 Sekunden sind der Hook.
- Untertitel in der Originalsprache, Wort für Wort, Flüche zensiert. Der Creator-Name wird 5 s eingeblendet, dazu kommt die Quelle in der Beschreibung.
- „Nicht speziell für Kinder“ wird bei jedem Upload gesetzt und geprüft. `yt.py recent` korrigiert alte Videos.
- ~10–12 Hashtags pro Video (Streamer + Spiel + Basis-Set).
- Evergreen-Spiele füllen den Puffer. Tagesaktuelle Clips (z. B. ein großes neues Spiel) kommen nur frisch in einen „Frisch-Slot“ für den nächsten Tag (`shortqueue.py bump`), weil sie nach 3 Tagen kaum noch Aufrufe holen.
- Gesperrte Creators und Creators mit Flop-Cooldown werden übersprungen.

**Rechte:** Die Shorts nutzen fremde Stream-Ausschnitte. Das kann Copyright-Claims auslösen. Quelle und Creator werden immer genannt.

---

## 8. Optional: Skills

Die Automation braucht keinen Skill. Diese Skills helfen bei Handarbeit rund um den Kanal: Titel, SEO, Kapitel, Retention, Hooks.
Skills liegen global in `~/.claude/skills/<name>/SKILL.md` (gelten in jedem Projekt) oder im Projekt unter `<projekt>/.claude/skills/` (gelten nur dort). Eine laufende Sitzung lädt neue Skills erst nach einem Neustart.
Doku: https://docs.claude.com/en/docs/claude-code/skills

Installation mit der skills-CLI (https://skills.sh, Quelle https://github.com/vercel-labs/skills). Das Argument `-g` installiert global:
```powershell
npx skills add jakeschincariol/youtube-agent-skill -g
```
```powershell
npx skills add social-media-skills/skills -g
```
```powershell
npx skills add DietrichGebert/ponytail -g
```
```powershell
npx skills add vercel-labs/skills --skill find-skills -g
```
Alternativ das Repository klonen und die Skill-Ordner von Hand nach `~/.claude/skills/` kopieren.

| Skill | Quelle (Lizenz) | Wofür |
|---|---|---|
| `yt-package` | https://github.com/jakeschincariol/youtube-agent-skill (MIT) | Titel und Thumbnail-Text prüfen |
| `yt-seo` | 〃 | Beschreibung, Tags |
| `yt-chapters` | 〃 | Kapitel für lange Videos |
| `yt-shorts` | 〃 | Shorts-Momente in einem langen Video finden |
| `yt-script` | 〃 | Skript und Hook für eigene Videos |
| `yt-edit` | 〃 | Schnittliste aus einem Transkript |
| `yt-retention` | 〃 | Retention-Export aus YouTube Studio auswerten |
| `yt-audit` | 〃 | ganzen Kanal prüfen |
| `yt-viral` | 〃 | was in der Nische gerade läuft |
| `yt-plan` | 〃 | Upload-Plan |
| `yt-comment` | 〃 | Antworten auf Kommentare |
| `short-form-video-script` | https://github.com/social-media-skills/skills (MIT) | Shorts-Skripte |
| `hook-writer` | 〃 | Hooks und erste Zeilen |
| `brand-profile` | 〃 | Kanalprofil, wird von den anderen Social-Skills gelesen |
| `content-calendar` | 〃 | Posting-Rhythmus |
| `ponytail` | https://github.com/DietrichGebert/ponytail (MIT) | einfacher Code beim Ändern der Skripte |
| `find-skills` | https://github.com/vercel-labs/skills | weitere Skills finden |

Die `yt-*`-Skills lesen eine Stil-Datei unter `~/.claude/youtube/voice.md` (eigene Stimme, Zielgruppe, Tonfall). Diese Datei einmal anlegen und ausfüllen.

---

## 9. Optional: Plugins und MCP-Server

Plugins in der App über **Customize → Plugins** installieren, oder in der CLI mit `/plugin`. Doku: https://docs.claude.com/en/docs/claude-code/plugins

| Plugin | Quelle | Wofür |
|---|---|---|
| `github`, `commit-commands`, `gitkraken` | Marketplace `claude-plugins-official`: https://github.com/anthropics/claude-plugins-official | Git und GitHub aus Claude heraus |
| `claude-mem` | https://github.com/thedotmack/claude-mem | Gedächtnis über Sitzungen hinweg |

In der CLI:
```text
/plugin install github@claude-plugins-official
/plugin marketplace add thedotmack/claude-mem
/plugin install claude-mem@thedotmack
```

**MCP-Server `poe2-optimizer`** (nur für Path-of-Exile-2-Shorts: erklärt Builds und Mechaniken):
```powershell
py -m pip install poe2-mcp
```
```powershell
claude mcp add poe2-optimizer -s user -e PYTHONUTF8=1 -e PYTHONIOENCODING=utf-8 -- poe2-mcp
```
Quelle: https://pypi.org/project/poe2-mcp/ · MCP-Doku: https://docs.claude.com/en/docs/claude-code/mcp
Falls `poe2-mcp` nicht im `PATH` liegt, den vollen Pfad zur `poe2-mcp.exe` im `Scripts`-Ordner der Python-Installation angeben.

Composio oder andere Connectoren braucht die Automation **nicht**.

---

## 10. Checkliste

- [ ] Claude-Abo + Desktop-App, Code-Tab geöffnet (Abschnitt 1)
- [ ] Python, ffmpeg, Node.js und Firefox installiert und geprüft (Abschnitt 2)
- [ ] Python-Pakete installiert (Abschnitt 3)
- [ ] Google-Projekt mit API aktiviert, App „In Produktion“, `client_secret.json` abgelegt (Abschnitt 4)
- [ ] `CHANNEL` in `yt.py` gesetzt, `py auto/yt.py auth` ausgeführt, `recent` funktioniert
- [ ] `watchlist.json`, `DAILY.md` und `WEEKLY.md` an den eigenen Kanal angepasst (Abschnitt 5)
- [ ] `shortqueue.py status` und `find_videos.py` laufen von Hand
- [ ] Zwei geplante Aufgaben angelegt und mit „Run now“ getestet (Abschnitt 6)
- [ ] YouTube Studio zeigt die nächsten 3 Tage als geplant
- [ ] Optional: Skills, Plugins und MCP-Server (Abschnitte 8–9)

## Häufige Probleme

| Meldung | Lösung |
|---|---|
| `no valid token` | `py auto/yt.py auth` erneut ausführen. Steht die App noch auf „Testen“, auf „In Produktion“ stellen |
| `signed in as channel …` | Beim `auth` den falschen Kanal gewählt. Noch einmal `auth` ausführen und den richtigen Kanal wählen |
| `quotaExceeded` | Warten bis 09:00 Uhr. Der 3-Tage-Puffer fängt das ab |
| yt-dlp: „Sign in to confirm …“ oder fehlende Formate | yt-dlp aktualisieren, Node.js prüfen, Firefox schließen (Cookies) |
| `python` wird nicht gefunden | unter Windows `py` verwenden |
