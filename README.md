# Bewerbius – Bewerbung in Rekordzeit (Phase 4 / 0.4.0)

Eigenständiger PDF-Kern mit visuellem Template-Editor, lokalem Kompetenzprofil und Anschreibengenerierung über n8n/OpenAI. PDF-Editor und Profil funktionieren weiterhin ohne OpenAI. Die KI-Erstellung benötigt einen aktivierten n8n-Workflow und OpenAI-Credentials. Keine Verbindung zum bisherigen persönlichen Bewerbungsgenerator. Alle Beispieldaten sind fiktiv. Noch keine öffentliche oder produktive Mehrbenutzer-Anwendung.

## Docker-Installation

Im entpackten Projektverzeichnis ausführen:

```bash
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:18084/health
python3 smoke_test.py
```

Der Test importiert `examples/demo.pdf`, prüft zwei neue Textzeilen und schreibt `phase1-test.pdf`. Die API ist nur über den lokalen Host-Port 18084 veröffentlicht; intern nutzt sie 8020. Falls 18084 belegt ist, Port in `docker-compose.yml` und `--url` im Test anpassen. Es gibt keine Authentifizierung: nicht direkt öffentlich zugänglich machen. Docker erstellt ein separates Volume `templates` und ein eigenes Compose-Netzwerk. Der alte Generator bleibt unverändert. Entfernen mit `docker compose down` (Vorlagen bleiben erhalten); `docker compose down -v` löscht zusätzlich die Vorlagen dieses Projekts. Der API-Aufruf `DELETE /templates/{id}` löscht eine einzelne gespeicherte Vorlage.

API-Dokumentation: `http://127.0.0.1:18084/docs`. Für einen entfernten Server kann der Benutzer per SSH Port 18084 weiterleiten (`ssh -L 18084:127.0.0.1:18084 pixel@SERVER-IP`).

## Anschreiben erstellen (Phase 4)

[Einrichtung von n8n und OpenAI](docs/n8n-setup.md) – verpflichtend für die KI-Erstellung. Workflow: `workflows/bewerbius-v1.json`. Die Anwendung sendet die freigegebenen KI-Blöcke an n8n, kontrolliert die Antwort, setzt Feldwerte lokal und rendert die PDF. Fehlende Pflichtwerte oder nicht auflösbare Layoutfehler blockieren die Ausgabe. Die Oberfläche zeigt die erzeugten Texte, Recherchequellen und einen PDF-Download.

| Methode | Endpunkt | Funktion |
|---|---|---|
| GET | `/applications/status` | Lokale Konfiguration vorhanden? (kein Verbindungstest) |
| POST | `/applications/generate` | Gespeicherte Anschreibenvorlage + Profil + Stellenanzeige → PDF als Base64, Textbereiche und Quellen |

Bei der KI-Erstellung entstehen externe API-Aufrufe und Kosten. Es gibt noch keine unabhängige Korrekturrunde; Rechtschreibung ist Teil des Schreibprompts. Lebensläufe folgen in Phase 5. Kein automatischer Versand, keine Historie.

## Visueller Editor (Phase 2)

Öffne `http://127.0.0.1:18084/` im Browser. Bei Remote-Installation zuerst auf dem Client einen SSH-Tunnel öffnen:

```bash
ssh -N -L 18084:127.0.0.1:18084 pixel@SERVER-IP
```

PDF importieren, Textbereich in Vorschau oder Liste auswählen, Modus und optionale Bezeichnung einstellen. Alle Bereiche sind zunächst gesperrt. Manuell speichert den Ersatztext; dynamisches Feld legt einen späteren Feldtyp fest; KI-Anpassung und KI-Neugenerierung speichern Anweisungen. Letztere drei Modi können mit temporären Testtexten geprüft werden, führen noch keine automatischen Ersetzungen durch. Speichern persistiert die Regeln im bestehenden Docker-Volume; Export liefert die Konfiguration als JSON. Layoutprüfung und Test-PDF verwenden die gespeicherten Regeln. Testtexte werden nicht persistent gespeichert. Die Vorschau zeigt das Original mit anklickbaren Bereichen, nicht das gerenderte Ergebnis; dieses steht als PDF-Download bereit. Die Bearbeitungsfläche kann in PDF-Punkten erweitert werden, soweit kein anderer Text kollidiert.

Die Editor-Endpunkte `/editor/templates/{tid}/config`, `/editor/templates/{tid}/pages/{page_number}.png`, `/editor/templates/{tid}/preflight` und `/editor/templates/{tid}/render` verwenden die gespeicherte Freigabe. Die Phase-1-Endpunkte `/preflight` und `/render` bleiben für technische Tests rückwärtskompatibel und prüfen nur die technischen Blockgrenzen, nicht die Editor-Regeln. Die neue `/applications/generate`-API verwendet die gespeicherte Editor-Konfiguration serverseitig und prüft die Freigaben unabhängig von der KI. Keine Nutzerverwaltung, keine öffentliche Freigabe. Eine Vorlage pro PDF-Datei (SHA256); erneuter Import derselben Datei öffnet ihre bestehende Konfiguration.

Update von Phase 1: Archiv in das bestehende `/opt/application-generator` entpacken und `docker compose up -d --build` ausführen. Kein `down -v`, damit die Vorlagen erhalten bleiben. Der Port bleibt 18084.

## Kompetenzprofil (Phase 3)

Im Menü **Mein Profil** lässt sich eine UTF-8-JSON-Datei (bis 512 KiB) importieren, bearbeiten, prüfen, speichern, exportieren und löschen. Die Übersicht zeigt das letzte validierte Profil bzw. den validierten Entwurf. Der Import überschreibt die gespeicherten Angaben erst nach ausdrücklichem Speichern. Der Wechsel zwischen Vorlagen und Profil behält beide Entwürfe im Browser; beim Schließen der Seite werden ungespeicherte Änderungen verworfen (mit Browser-Warnung, soweit unterstützt). Die mitgelieferten Beispiele sind fiktiv und müssen vor Verwendung ersetzt werden.

- `schemas/profile.schema.json`: JSON-Schema für externe Werkzeuge.
- `examples/profile.template.json`: leeres Profil.
- `examples/profile.example.json`: fiktives vollständiges Beispiel.
- `docs/profile-generation-prompt.txt`: Prompt zur Erstellung eines Profils in ChatGPT, ebenfalls in der Oberfläche verfügbar.

Ein minimales Profil kann beispielsweise `{"skills":[{"name":"Excel"}]}` enthalten. Version 1.0, Listen und fehlende Einstufungen werden mit neutralen Standardwerten ergänzt; unbekannte optionale Angaben bleiben weg. Sprache ist standardmäßig Deutsch, `invent_experience` ist immer `false`. Einstufungen, Erfahrungen, Zeiträume und Erfolge müssen vom Bewerber selbst bestätigt werden. Die Schema-Prüfung prüft keine faktische Richtigkeit. Unbekannte Felder und doppelte JSON-Schlüssel werden abgelehnt. Datumsfelder unterstützen YYYY oder YYYY-MM; widersprüchliche Zeiträume werden zusätzlich serverseitig geprüft.

### Profil-API (für spätere n8n-Integration)

| Methode | Pfad | Zweck |
|---|---|---|
| GET | `/profiles/schema` | Schema abrufen |
| GET | `/profiles/current` | Gespeichertes Profil abrufen (null, wenn keines vorhanden) |
| POST | `/profiles/validate` | JSON prüfen/normalisieren, ohne zu speichern |
| PUT | `/profiles/current` | Validieren und lokal speichern |
| DELETE | `/profiles/current` | Gespeichertes Profil löschen |

Die API speichert genau ein Profil atomar unter `/app/data/profiles/profile.json` im bestehenden Docker-Volume. Vorlagen bleiben davon unabhängig. Keine zusätzlichen Container oder Datenbanken nötig. Exporte und Backups sind getrennte Kopien und werden durch Löschen in der UI nicht entfernt. Kein öffentliches Hosting: wie in Phase 2 existiert noch keine Authentifizierung; nur lokal bzw. über vertrauenswürdigen SSH-Tunnel erreichbar halten. Die Profil-API gibt keine Informationen an OpenAI weiter. Phase 4 übermittelt beim ausdrücklich bestätigten Generieren die Kompetenzdaten ohne separates Kontaktobjekt und freigegebene KI-Texte an n8n/OpenAI.

Sicherer Funktionstest ohne Überschreiben des persönlichen Profils:

```bash
python3 smoke_test.py
curl -fsS -H 'Content-Type: application/json' --data-binary @examples/profile.example.json http://127.0.0.1:18084/profiles/validate
```

Update von Phase 2: Archiv im bestehenden Projektverzeichnis entpacken und `docker compose up -d --build` ausführen. Projektname, Port und Volume bleiben gleich. Der neue Produktname und Claim sind eingebaut; das B-Platzhalterlogo wird erst nach Bereitstellung des echten Logos ersetzt.

## Eigene PDF testen

Original aus dem Designprogramm verwenden, nicht die alte fehlerhafte generierte PDF.

```bash
curl -fsS -H 'Content-Type: application/pdf' --data-binary @/pfad/zur/vorlage.pdf \
  http://127.0.0.1:18084/analyze > analyse.local.json
python3 -m json.tool analyse.local.json
```

Die Antwort enthält `template_id`, Seitenabmessungen, `blocks`, stabile Block-IDs (innerhalb derselben Datei und Engine-Version), Originaltext, `bbox`, `area`, Schrift, Schriftgröße, RGB-Farbwert, Deckkraft, Zeilenabstand und geschätzte Zeichenanzahl. Koordinaten sind in PDF-Punkten ab der linken oberen Ecke. `bbox` ist die erkannte Originalfläche; `area` ist die konservativ geschätzte Bearbeitungsfläche. Die Zeichenanzahl basiert auf dem Originaltext und ist ein Richtwert, keine garantierte Kapazität. Die echte Kapazität hängt von Glyphenbreiten, Zeilenumbrüchen und den gewählten Grenzen ab. Alle Blöcke sind standardmäßig gesperrt: nur explizit in `edits` benannte Blöcke werden verändert. `editable: false` bedeutet technisch gesperrt.

Beispiel für `request.local.json` (ID und Textblock aus der eigenen Analyse einsetzen):

```json
{
  "template_id": "SHA256_AUS_ANALYSE",
  "edits": [
    {"block_id": "p1-b006", "text": "Neuer Inhalt", "allow_font_fallback": false, "min_font_scale": 1.0}
  ]
}
```

```bash
curl -fsS -H 'Content-Type: application/json' --data-binary @request.local.json \
  http://127.0.0.1:18084/preflight
curl -fsS -H 'Content-Type: application/json' --data-binary @request.local.json \
  http://127.0.0.1:18084/render -o test.pdf
```

Optionale `area: [x0,y0,x1,y1]` erweitert die ursprüngliche Fläche, sofern kein anderer erkannter Text überlappt. Flächen müssen den Originalblock enthalten. `min_font_scale: 0.95` erlaubt eine Reduktion bis 95 %; Standard ist 100 %. `allow_font_fallback: true` erlaubt bei fehlender Originalschrift eine Ersatzschrift; standardmäßig wird ein Fehler gemeldet. Bei Überlauf liefert Preflight `ok: false` und einen maschinenlesbaren `problem`-Datensatz, inklusive `block_id` und, soweit verfügbar, maximaler Zeilenzahl. Die Render-API verweigert bei Fehlern die PDF-Ausgabe mit HTTP 422. Es gibt keine automatische KI-Kürzung in Phase 1.

## Endpunkte

| Methode | Pfad | Zweck |
|---|---|---|
| GET | `/health` | Status |
| POST | `/analyze` | PDF-Bytes hochladen, lokal speichern und analysieren |
| GET | `/templates/{tid}` | Erkennung für gespeicherte Vorlage |
| GET | `/templates/{tid}/pdf` | Originaldatei |
| DELETE | `/templates/{tid}` | Gespeicherte Vorlage löschen |
| POST | `/preflight` | Vollständigen Render-Vorgang ohne Download prüfen |
| POST | `/render` | Geprüfte PDF ausgeben |

## Lokal ohne Docker

Python 3.13 und Poppler (`pdftotext`) auf dem PATH erforderlich. Unter Debian/Ubuntu: `sudo apt install poppler-utils`.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python cli.py analyze examples/demo.pdf
python cli.py preflight examples/demo.pdf examples/edits.json
python cli.py render examples/demo.pdf examples/edits.json result.pdf
pip install pytest httpx
python -m pytest -q
```

Optional: `uvicorn server:app --host 127.0.0.1 --port 18084`.

## Umfang und Grenzen

- Textbasierte PDFs (1–20 Seiten, max. 20 MiB), horizontale Textbereiche mit einheitlichem Stil. Gruppierung ist heuristisch; nicht alle Absätze oder Spalten werden korrekt erkannt. Gemischte Formatierung bleibt technisch gesperrt.
- Echte Textredaktion statt Übermalen oder Einbetten einer alten Seite. Bilder und Vektorgrafiken sollen erhalten bleiben. Ersetzte Links werden entfernt. Geschützte extrahierbare Zeichen werden vor und nach dem Schreiben kontrolliert. Zusätzlich vergleicht Poppler die extrahierte Zeichenmenge mit MuPDF und blockiert erhebliche Abweichungen. Das erkennt viele versteckte/überlagerte Texte, ist aber keine vollständige PDF-Datenschutz- oder Malwareprüfung.
- Die Engine erkennt keine Kollisionen mit sämtlichen Grafiken, Bildern oder Schmuckelementen. Erweiterte Flächen deshalb visuell prüfen. Positionen bleiben fest; kürzere Absätze erzeugen ggf. Leerraum, kein automatisches Nachrücken. Es gibt noch keinen Absatzfluss über Seiten. Keine Garantie für beliebige PDF-Layouts, komplexe Schriften, Scans, in Pfade umgewandelte Texte, Formularfelder, gedrehte Seiten oder fehlende Glyphen. Nur vertrauenswürdige lokale PDF-Dateien verwenden.
- `templates` enthält Original-PDFs und damit persönliche Daten. Zugriff, Löschung und Backups sind lokal zu organisieren. Kein öffentliches Hosting ohne Authentifizierung, Quotas, Isolierung und weitere Sicherheitsprüfung. Die API enthält noch keine Nutzerverwaltung.
- Phase 2 enthält visuellen Editor, Feldtypen und persistente Konfiguration. Zusammenführen/Trennen einzelner erkannter Bereiche ist noch nicht implementiert; Grenzen lassen sich numerisch erweitern. Phase 3 enthält das Skills-/Kompetenzprofil; es gibt ein Profil pro Installation. Phase 4 enthält den generalisierten n8n-Workflow, OpenAI-Credential-Anleitung und automatische Kürzung freigegebener KI-Abschnitte. Kein API-Key in diesem Paket.
- Lizenz vor Veröffentlichung klären: PyMuPDF/MuPDF werden unter AGPL bzw. kommerzieller Lizenz angeboten; Poppler und weitere Abhängigkeiten ebenfalls berücksichtigen. Keine finale Projektlizenz gewählt. Eingebettete Fonts nur aus den vom Benutzer bereitgestellten PDFs zur Laufzeit verwenden, keine Fontdateien werden ausgeliefert.

## Teststand

13 automatisierte Tests lokal bestanden (inkl. API, mehrseitiger PDF, Überlauf, Kollision, Original unverändert, doppelte Blocks, versteckter Text und abgeschnittener eingebetteter Seite). Zusätzlich private Originalvorlage separat geprüft: 28 Gruppen, sechs Hauptabsätze getrennt, Ersatz der Einleitung mit eingebetteter Roboto-Schrift; keine Pixeländerung außerhalb des bearbeiteten Bereichs im geprüften Render. Die zuvor fehlerhafte PDF wurde mit 3299 abweichenden Nicht-Leerzeichen erkannt und abgelehnt. Die privaten Dateien sind nicht Teil des Archivs. Phasen 1–3 wurden auf dem Zielserver erfolgreich installiert. Phase 2: 18 automatisierte Backend- und Regressionstests bestanden; privater Original-PDF-Import (28 Bereiche), PNG-Vorschau, Konfiguration, Preflight und Render erfolgreich. Browser-End-to-End-Test durch Browser-Richtlinie (lokale HTTP-Navigation blockiert) nicht ausführbar. Die Phase-2-Oberfläche wurde auf dem Zielserver vom Nutzer geöffnet und als funktionierend bestätigt.

Phase 3: 24 automatisierte Backend-/Regressionstests bestanden, inklusive Profilvalidierung, Speicherung, erneutes Abrufen, Löschen, Schema, ungültige Daten und PDF-Editor. JavaScript-Syntaxprüfung bestanden. Browsernavigation zum lokalen Testserver wurde mit ERR_BLOCKED_BY_ADMINISTRATOR verweigert; Phase-3-Docker-Build, Smoke-Test und Profilvalidierung wurden auf Raptor erfolgreich ausgeführt.

Phase 4: 33 Python-Tests bestanden, davon 9 neue mit simuliertem Workflow einschließlich realem lokalem HTTP-Transport. 6 JavaScript-Workflow-Tests mit simulierten OpenAI-Antworten bestanden. JavaScript-Syntaxprüfung bestanden. Browsernavigation zum lokalen Server erneut mit ERR_BLOCKED_BY_ADMINISTRATOR verweigert. Kein Docker-Build, n8n-Live-Import oder echter OpenAI-Aufruf in der Testumgebung durchgeführt. Diese Prüfungen stehen auf Raptor aus.

### Update 0.4.1

Verbindliche Block-IDs im Structured-Output-Schema, Schrittfehler mit HTTP 502, Diagnose-ID und Logs, deutlich sichtbare Formularfehler sowie Schutz vor Generierung mit ungespeicherten Entwürfen. Workflow v1.1 neu importieren, bisherigen Bewerbius-Workflow deaktivieren, Credentials erneut zuweisen und aktivieren. Details: `docs/n8n-setup.md`.

### Update 0.4.2 – Pflichtfelder und Bewerbius-Branding

- Anschreiben erfordern sechs ausdrücklich als **Dynamisches Feld** konfigurierte Bereiche: Unternehmen, Straße/Hausnummer, PLZ/Ort, Stellenbezeichnung, Anrede und Datum. Gesperrte bzw. KI-/manuelle Abschnitte zählen nicht als Zuordnung. Kein Feld wird bei Auswahl des Modus automatisch zugewiesen.
- Im Editor zeigt die Checkliste den aktuellen Entwurf an; Speichern bleibt auch bei unvollständiger Vorlage möglich. Im Bereich Erstellen wird dagegen ausschließlich die gespeicherte Konfiguration geprüft. Die Bereitschaftsprüfung (`GET /editor/templates/{tid}/readiness`) und die Generierungs-API nutzen dieselbe serverseitige Pflichtfeldliste. Fehlende Zuordnungen oder benötigte persönliche Profilwerte verhindern den n8n-Aufruf. Nicht ermittelbare dynamische Werte verhindern die PDF-Ausgabe; bei fehlender Firmenanschrift bitte die vollständige Anschrift manuell angeben.
- Das bisherige technische PDF-Rendering und der Editor-Test bleiben für Entwürfe nutzbar. Die sechs Pflichtfelder gelten nur für Anschreiben; Lebenslaufregeln folgen in Phase 5. Vorlagen mit kombinierten Feldern (z. B. Anschrift als ein untrennbarer Block) benötigen getrennte Textbereiche, bis eine entsprechende Funktion umgesetzt ist. Die bisherige `examples/demo.pdf` dient weiterhin dem Engine-Smoke-Test, nicht als vollständige Anschreibenvorlage für den KI-Workflow.
- Original-SVG als Logo und Favicon, rot-neutrales Branding. Kein externes Asset. n8n v1.1, Webhook, Credentials und Docker-Volume bleiben unverändert.
- 39 Python-Tests und 8 simulierte Workflow-Tests bestanden. JavaScript-Syntax geprüft. Live-Browser-/OpenAI-/Docker-Test auf Zielserver weiterhin offen.


### Update 0.4.3 – Adaptive Textflächen und gemeinsame Anschrift

- Die PDF-Engine berechnet automatisch zusätzliche nutzbare Breite und Höhe bis zu benachbarten Textflächen, erkannten Grafiken und Seitenrändern. Die Gruppierung und Block-IDs bleiben unverändert. Die Grenzen sind konservative Rechtecke; komplexe Grafiken, Masken und Mischlayouts können weiterhin eine manuelle Fläche erfordern. Bestehende explizite Flächen bleiben erhalten; mit „Automatische Fläche wiederherstellen“ wird wieder die automatische Fläche verwendet. Die Schriftgröße bleibt standardmäßig unverändert. Kein automatischer Beschnitt, keine Kürzung von Firmenname/Anschrift, keine Verschiebung geschützter Texte.
- Fünf Pflichtfelder für Anschreiben: Unternehmen, Anschrift (`company_address`), Stellenbezeichnung, Anrede und Datum. Anschrift enthält Straße/Hausnummer und PLZ/Ort auf zwei Zeilen. Alte Vorlagen mit beiden getrennten Feldern gelten weiterhin als vollständig. Die getrennten Optionen erscheinen nur beim Bearbeiten eines bereits so zugeordneten Altbestands. Nicht mehr benötigte alte Textbereiche müssen bewusst manuell geleert werden; gesperrte Texte bleiben unverändert.
- Optional unter Erstellen eine zweizeilige Anschrift eintragen. Manuelle Angaben haben Vorrang. Der vorhandene n8n-Vertrag bleibt unverändert: Recherche liefert weiterhin `company_street` und `company_postal_city`; Bewerbius kombiniert die Werte lokal. Der bestehende Workflow v1.1 muss nicht neu importiert werden.
- Fehlt eine recherchierte Anschrift, gibt `/applications/generate` ein `address_required`-Ergebnis mit temporärer Entwurf-ID statt einer PDF zurück. Die Weboberfläche bietet die manuelle Ergänzung an; `/applications/complete-address` verwendet den bereits erzeugten Text erneut und prüft das Layout. Eine nötige KI-Layoutkürzung kann weiterhin zusätzliche API-Aufrufe auslösen. Es wird keine unvollständige PDF zum Download angeboten. Die Entwurf-ID gilt 30 Minuten, nur im laufenden Prozess, nur für einen Entwurf; neue Generierung oder geänderte Vorlage/Profil erfordern einen neuen Auftrag. Der Entwurf wird nicht in einer Datenbank persistiert. Keine öffentliche Freigabe.


### Update 0.4.4 – Absatzlänge, Betreff, Datum und PDF-Performance

- KI-Textabschnitte orientieren sich an der Zeichenlänge des Originalabsatzes (Leerraum normalisiert). Ziel: Originallänge, ideal 85–105 %, maximal 110 %. Bei kleinerer verfügbarer Fläche gilt die Layoutprüfung. Zu kurze Abschnitte (<85 %) werden als Hinweis angezeigt, nicht durch erfundene Fakten aufgefüllt. Maximal zwei Korrekturen je Block und zehn pro Auftrag; keine Kürzungen von Adressfeldern, Betreff oder gesperrten Texten.
- Deutscher Betreff: `Bewerbung als [Stellenbezeichnung]`; doppelte Präfixe werden entfernt. Datum: `02. Dezember 2026` (Beispiel; aktuelles Datum, Europe/Berlin). Englisch behält Stellentitel und ISO-Datum.
- PDF-Redaktionen werden für sichere Textzeilen gebündelt. Bei möglicher Überschneidung mit geschützten Zeichen wird zeichenweise gearbeitet. Beide unabhängigen Textprüfungen bleiben aktiv.
- Hinweise bei mehrfach zugeordneten dynamischen Feldern oder gleichzeitig kombinierter und alter getrennter Anschrift. Gesperrte Absätze mit alten Arbeitgebernamen müssen vom Benutzer zur Bearbeitung freigegeben werden.
- Workflow `workflows/bewerbius-v1.json` (v1.2) importieren, bisherigen Workflow deaktivieren, vorhandene Header-Auth- und OpenAI-Credentials neu zuweisen, veröffentlichen. Pfad `bewerbius-v1` und Token unverändert.
- Beispielpaket Alex Schulze enthält ausschließlich fiktive Angaben. Für diesen Test Unternehmen, Ansprechpartner und Anschrift manuell eintragen; die echte Webrecherche kann bei einem erfundenen Unternehmen keine verlässlichen Ergebnisse liefern.

### Update 0.4.5 – Beschädigte Recherchetexte

Workflow v1.3 verwirft Recherchefelder mit Steuer- oder Ersatzzeichen und versucht eine Adressnachrecherche. Bei weiterhin ungültiger Anschrift fordert der PDF-Service die manuelle Ergänzung an, ohne die KI-Absätze erneut zu generieren. Manuelle Anschriften haben Vorrang. Fehlerhafte KI-Blöcke werden weiterhin abgelehnt und mit Block-ID protokolliert. Keine automatische Rekonstruktion fehlender Buchstaben.

### Update 0.4.6 – Originalabsätze und Groß-/Kleinschreibung

Workflow v1.4 erforderlich (bestehende Webhook-URL und Credentials). Im Anschreiben erhalten KI-Blöcke die tatsächliche Originalzeilenzahl, Zeichenziel und ihre Position zur Anrede. Der Server ermittelt den direkt folgenden Textblock geometrisch, einschließlich gesperrter Blöcke. Nur für deutsche KI-Texte werden eindeutige grammatische Satzanfänge nach der Komma-Anrede sowie ausgewählte Rechtschreibfehler lokal korrigiert; die allgemeine Rechtschreibprüfung bleibt Teil der KI-Anweisung. Keine Änderungen an manuellen oder gesperrten Texten. Der Renderer verwendet für KI-Absätze die ursprüngliche Breite (oder explizit konfigurierte Fläche), Originalschrift bevorzugt und verbindliche Originalzeilenzahl. Zu kurze bzw. lange Absätze lösen gezielte Korrekturen aus (max. zwei pro Block, zehn pro Auftrag); keine Leerzeilen, keine erfundenen Füllfakten. Bei nicht auflösbarem Unterschied wird die PDF-Ausgabe mit Block-ID sowie Ist-/Sollzeilen abgebrochen, nicht stillschweigend mit Lücken ausgegeben. Dynamische Felder bleiben adaptiv. Zeichenobergrenze wie bisher 110 %; bei Konflikten mit dem Zeilenziel kann eine manuelle Anpassung der Vorlage erforderlich sein. Keine automatische Verschiebung geschützter Blöcke. Logs: paragraph_fit bzw. layout_failed mit Ziel-/Istzeilen. Tests: python -m pytest; node tests/test_workflow.cjs.

### Update 0.4.7 – Zeilenbasierte Korrektur

Workflow v1.5 erforderlich. Die Zeichenanzahl ist nur noch eine Orientierung; die tatsächliche Originalzeilenzahl bei unveränderter Schriftgröße ist das verbindliche Kriterium. Korrekturen erhalten gemessene Ist-/Sollzeilen, Zeichenrichtwert und vorherige Messungen. Maximal vier Versuche pro Block und zwanzig pro Auftrag, auch bei unveränderter KI-Antwort. Keine Änderungen an gesperrten Bereichen. Bei endgültigem Fehler keine PDF-Ausgabe.

### Update 0.4.8 – Mehrere Absatzvarianten, Stil und Branding

Workflow v1.6 installieren (gleicher Produktions-Webhook und Credentials). Der Server fordert bei einem Layoutfehler bis zu drei alternative Formulierungen pro Korrektur an; alte Einzelantworten bleiben technisch lesbar, nutzen aber nicht die neue Variantenauswahl. Jede Variante wird vor dem vollständigen Rendern mit exakt demselben `prepare`-Layoutcode und den Originalschriftmetriken gemessen. Die erste passende Variante wird gewählt; falls keine passt, wird anhand des Zeilenabstands zum Ziel und der gemessenen Zeilenbreiten eine Variante für die nächste Runde ausgewählt. Die Originalzeilenzahl und Originalschriftgröße bleiben verbindlich; maximal vier Korrekturaufrufe je Block und zwanzig insgesamt. Keine automatische Änderung gesperrter Blöcke, kein künstliches Auffüllen, keine stillschweigende Ausgabe fehlerhafter Layouts. Logs: `repair_candidate`, Block-ID, Ist-Zeilen, Zeichenanzahl und Passstatus ohne Bewerbungstext. Mehrere Varianten pro Aufruf können die Ausgabetoken erhöhen. Keine Garantie, dass echte KI-Antworten für jeden Absatz eine passende Variante enthalten.

Schreib- und Reparaturprompts verlangen natürlichen Stil, korrekte Orthografie, keine langen Gedankenstriche oder Floskeln und das Malzeichen für numerische Abmessungen. Lokale Normalisierung nur für KI-Fließtext vor jeder Layoutmessung: Gedankenstriche durch passende einfache Interpunktion, numerische Bereiche mit bis/to, numerisches x/X durch ×; normale Bindestriche bleiben erhalten. Die allgemeine Stilqualität ist weiterhin vom Modell abhängig. Das vom Anwender gelieferte Bewerbius-SVG ist Hauptlogo und Favicon, das DP-SVG steht neben der Versionsanzeige. Keine Profildaten und keine persönlichen Bewerbungsunterlagen werden mitgeliefert.
