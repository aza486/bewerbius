# Bewerbius – Bewerbung in Rekordzeit

![Bewerbius – Bewerbung in Rekordzeit](docs/screenshots/cover.webp)

> **v0.6.0-rc.1 · Beta · Phase 5**
>
> Die Anschreibengenerierung mit GPT-6 Luna wurde in v0.5.0 erfolgreich erprobt. v0.6.0-rc.1 ergänzt die stellenbezogene Optimierung vorhandener Lebenslauf-PDFs. Die echte n8n-/Browser-Abnahme und die Sicherheits- und Drittanbieterprüfung stehen noch aus.

Bewerbius ist eine lokal betriebene Anwendung für individuelle KI-gestützte Bewerbungsanschreiben. Statt ein generisches Dokument zu erzeugen, verwendet Bewerbius eine eigene PDF-Vorlage, ein strukturiertes Kompetenzprofil und eine Stellenanzeige. Ziel ist es, die Inhalte auf die Stelle abzustimmen und das vorhandene Design zu erhalten.

## Funktionen

- Geführter Windows-Starter mit Prüfung der Voraussetzungen, automatischer lokaler n8n-Kontoerstellung und optionaler KI-Einrichtung.
- Einführung beim ersten Aufruf, kontextbezogene Editor-Sprechblasen beim ersten Anschreiben-Import und jederzeit erreichbare Werkzeughilfe.
- Import textbasierter PDF-Vorlagen mit automatischer Textblockerkennung.
- Lokale Schriftbibliothek mit frei verfügbaren Systemschriften (Liberation, DejaVu, Noto, Lato, Carlito, Caladea) und dauerhaftem TTF/OTF-Upload. Originalschrift zuerst, dann passende lokale Schrift; andere Schriften nur bei erlaubtem Fallback.
- Visueller Vorlageneditor mit Drag & Drop, dynamischen Feldern, kombinierten Empfängerfeldern und manueller Aufteilung an Zeilengrenzen.
- Gesperrte, manuelle und KI-bearbeitbare Textbereiche; Layout- und Schriftprüfung.
- Lokales, wiederverwendbares Kompetenzprofil mit JSON-Schema, Import, Export und Validierung.
- n8n-Workflow für Unternehmensrecherche, OpenAI-Textgenerierung und gezielte Layoutkorrekturen.
- Ergebnis-Editor mit PDF-Vorschau, manuellen Textkorrekturen ohne weitere KI-Aufrufe und gespeichertem Download-Dateinamen.
- Editierbarer Bewerbungs-E-Mail-Entwurf mit Kopierfunktionen; kein automatischer Versand.

## Einblicke

### Vorlageneditor

![Vorlageneditor mit Schnellzuordnung](docs/screenshots/template-editor.webp)

### Anschreiben erstellen

![Ergebnisansicht mit Bewerbungs-E-Mail](docs/screenshots/application.webp)

### Workflow

![n8n-Workflow für Recherche, Generierung und Korrekturen](docs/screenshots/workflow.webp)

Die Screenshots stammen aus dem Entwicklungsstand und enthalten anonymisierte bzw. fiktive Daten. Die [gestalteten Produkt-Mock-ups](docs/screenshots/visuals/) sind Illustrationen, keine zusätzlichen implementierten Funktionen.

## Architektur

```mermaid
flowchart LR
    UI["Web-Editor"] --> API["FastAPI / Python"]
    API --> PDF["PyMuPDF + Poppler"]
    API --> Local["Lokale Vorlagen und Profil"]
    API --> N8N["n8n"]
    N8N --> AI["OpenAI Responses API / Websuche"]
    AI --> N8N
    N8N --> API
    PDF --> Result["Geprüfte PDF"]
    Result --> UI
```

**Tech Stack:** Python, FastAPI, Pydantic, PyMuPDF, Poppler, JavaScript, HTML, CSS, Docker Compose, n8n und OpenAI.

## Installation (Windows)

Für die lokale Einzelplatzinstallation brauchst du Docker Desktop mit WSL 2 und Linux-Containern, einen Internetzugang zum erstmaligen Laden der Abhängigkeiten sowie für KI-Funktionen einen eigenen OpenAI-API-Key mit API-Abrechnung. Python, Node.js und ein separates n8n müssen nicht auf dem PC installiert werden.

1. Vollständiges Bewerbius-Repository auschecken oder einen vertrauenswürdigen Release-Quellcode entpacken. Die abschließenden Freigabeprüfungen stehen noch aus.
2. Docker Desktop starten.
3. `Start-Bewerbius.cmd` öffnen. Die Systemvoraussetzungen werden geprüft und die lokalen Container eingerichtet.
4. Bei Bedarf die KI-Einrichtung bestätigen und den OpenAI-API-Key verdeckt im Terminal eingeben. Die Einrichtung lässt sich überspringen und später nachholen.
5. Bewerbius öffnet sich unter [http://localhost:18084](http://localhost:18084). Beim ersten Aufruf erscheint die Einführung.

Die genaue Anleitung einschließlich Updates, Datensicherung, Fehlerbehebung und vorhandener Installationen steht in [Installation und Betrieb](docs/installation.md).

## Erste Bewerbung

1. **Vorlagen:** textbasiertes Anschreiben importieren. Unternehmen, Anschrift (alternativ das kombinierte Empfängerfeld), Stellenbezeichnung, Anrede und Datum zuordnen. KI-Absätze freigeben, übrige Inhalte gesperrt lassen. Speichern und Layout prüfen.
2. **Mein Profil:** eigenes Kompetenz-JSON importieren, prüfen und speichern. Schema, Beispiel und Profil-Prompt sind im Editor verfügbar.
3. **Erstellen:** gespeicherte Anschreibenvorlage auswählen, Stellenanzeige einfügen, bei Bedarf Sprache und Hinweise einstellen, externer Verarbeitung zustimmen und generieren.
4. Ergebnis und E-Mail-Entwurf prüfen, ggf. manuell korrigieren und PDF herunterladen. Bewerbius sendet keine Bewerbungen automatisch.

Das Info-Symbol bei der Schnellzuordnung erklärt alle Werkzeuge. Beide Einführungen lassen sich über die jeweiligen Info-Bereiche wiederholen.

## Entwicklungsumgebung

Mit einer vorhandenen n8n-Instanz siehe [n8n und OpenAI manuell verbinden](docs/n8n-setup.md). Die bestehende Server-Konfiguration und eine neue Windows-Komplettinstallation verwenden unterschiedliche Compose-Projekte und Datenvolumes. Nicht unüberlegt parallel auf demselben Port starten.

Für die isolierte Editor-Vorschau ohne Docker und ohne KI-Verbindung werden Node.js, Python 3.13, Poppler und geeignete lokale Schriften benötigt:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm run dev
```

Unter Windows: `py -3.13 -m venv .venv` und `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` (PowerShell). Die Vorschau läuft auf 127.0.0.1:18100, speichert ausschließlich in `data/editor-preview` und verwendet keine n8n-Zugangsdaten. Frontend-Änderungen werden nach Browser-Reload sichtbar.

### Tests

Linux: Poppler und die im Dockerfile genannten Schriftpakete installieren. Dann in einer separaten Entwicklungsumgebung:

```bash
.venv/bin/python -m pip install -r requirements.txt pytest httpx
.venv/bin/python -m pytest -q
node tests/test_workflow.cjs
node --test tests/test_onboarding_owner.cjs
npm run test:guides
```

Die Tests verwenden simulierte KI-Antworten und lokale Beispieldaten, keine OpenAI-API-Schlüssel. Der echte Installations- und Bewerbungstest bleibt davon unabhängig. Die [Release-Checkliste](docs/release-checklist.md) enthält die Abnahmekriterien.

## Lebenslaufoptimierung (v0.6)

1. Vorhandenes textbasiertes CV-PDF importieren und den Dokumenttyp Lebenslauf wählen.
2. KI-Erkennung oder lokale Vorschläge starten, Kategorien prüfen, gesammelt übernehmen und geeignete Beschreibungen ausdrücklich freigeben. Speichern.
3. Unter Erstellen → Lebenslauf optimieren die Stellenbeschreibung eingeben und der Übermittlung zustimmen. Ein gespeichertes Kompetenzprofil ist erforderlich.
4. Luna schlägt Umformulierungen ausschließlich für freigegebene Beschreibungen vor. Passende bereits im Original vorkommende Kompetenznamen dienen als Relevanzhinweise. Keine automatische Übernahme neuer Fakten aus anderen Stationen.
5. Textvorschläge prüfen oder bearbeiten, Layoutvorschau aktualisieren, Inhalt bestätigen und PDF herunterladen. Originalvorlage bleibt unverändert.

Der separate Workflow `workflows/bewerbius-resume-v1.json` (v1.1) muss in bestehenden Installationen importiert bzw. aktualisiert werden. Der Anschreiben-Workflow bleibt unverändert. Siehe [n8n-Setup](docs/n8n-setup.md). Fakten- und Layoutprüfungen reduzieren Risiken, sind aber keine semantische Wahrheitsgarantie; Nutzer müssen jede Aussage prüfen. Neue Layouts und mitgelieferte Designs folgen in v0.7.

## Roadmap

| Version | Schwerpunkt |
| --- | --- |
| 0.5.0 | Lokale Anschreibengenerierung, Komplettinstallation und Onboarding |
| 0.6.0 | Stellenbezogene Optimierung vorhandener Lebenslauf-PDFs (Release Candidate, praktische Abnahme offen) |
| 0.7.0 | Dynamische Lebenslauf- und Anschreibenerstellung aus Kompetenzprofil und Stellenangebot, mit einer kleinen Auswahl mitgelieferter Designvorlagen für Nutzer ohne eigene Dokumente (geplant) |
| 0.8.0 | UX, Performance und Stabilität (geplant) |
| 1.0.0 | Vollständiger Release (geplant) |

## Schriftarten

Die Docker-Installation bringt mehrere frei verfügbare Schriftfamilien mit. Über **Schriftarten** lassen sich weitere statische TTF-/OTF-Dateien hochladen und entfernen. Sie liegen im lokalen Datenvolume neben den Vorlagen, nicht im Repository. Verwende nur vertrauenswürdige Dateien, für die du die erforderlichen Nutzungs- und PDF-Einbettungsrechte besitzt. Variable Fonts, Font Collections und Webfonts werden beim Upload nicht unterstützt. Übereinstimmende interne Schriftbezeichnungen sind keine Garantie für identische Font-Versionen oder Metriken; das Layout wird weiterhin geprüft. Unter Linux ohne Docker sind die entsprechenden Systemschriften separat zu installieren.

## Datenschutz und Grenzen

Bewerbius ist derzeit für eine vertrauenswürdige lokale Einzelbenutzer-Umgebung ausgelegt. Die Weboberfläche und PDF-API haben keine Benutzer-Authentifizierung und dürfen nicht direkt öffentlich erreichbar gemacht werden. Vorlagen und Profil werden lokal gespeichert. Bei bestätigter KI-Erstellung werden Stelleninformationen, freigegebene Texte und relevante Profildaten an n8n und OpenAI übertragen. Auch freigegebene Originaltexte können personenbezogene Angaben enthalten. Prüfe erzeugte Inhalte und recherchierte Daten vor dem Versand.

Unterstützt werden textbasierte PDFs (1–20 Seiten, max. 20 MiB). Scans, komplexe Schriften, nicht extrahierbare Texte und ungewöhnliche Layouts werden nicht generell unterstützt. Layoutprüfung ersetzt keine visuelle Kontrolle. Ergebnisentwürfe sind temporär; eine dauerhafte Bewerbungshistorie ist noch nicht implementiert.

## Lizenz

Copyright © 2026 Daniel Podjapolski ([aza486](https://github.com/aza486)). Der eigene Bewerbius-Quellcode steht unter der [GNU Affero General Public License, Version 3 (AGPL-3.0-only)](LICENSE). Drittkomponenten und fremde Assets behalten ihre jeweiligen Lizenzbedingungen; insbesondere wird n8n nicht unter der Bewerbius-Lizenz weiterlizenziert. Die Wahl der Projektlizenz ersetzt nicht die Prüfung der Drittanbieterpflichten vor einer regulären Distribution.

---

Entwickelt von [aza486](https://github.com/aza486).

### Persönliche Passung und Unternehmensrecherche (Workflow v1.9)

Das optionale Profil enthält nun `hobbies`, `interests` und `values` als Textlisten. Bestehende Profile bleiben kompatibel; fehlende Listen sind leer. Nur bestätigte Angaben mit echtem Stellen- oder Unternehmensbezug verwenden, keine erzwungenen Hobbybezüge. Die Recherche erfasst konkrete Unternehmensaspekte mit Quellen-URLs zusätzlich zur Anschrift. Der Schreibauftrag plant alle Absätze gemeinsam; die redaktionelle Prüfung vergleicht Aussagen absatzübergreifend, und Layoutkorrekturen berücksichtigen die übrigen KI-Absätze. Wie bisher bleiben gesperrte Absätze unverändert. Persönliche Informationen werden beim Erstellen mit dem freigegebenen Profil an n8n/OpenAI übermittelt, nicht bei der öffentlichen Unternehmensrecherche. Prüfe die Ergebnisse und Quellen vor dem Versand. Die Anzahl der HTTP-Nodes und Credentials ändert sich nicht.

### Verbindliche Sprache und globale Hinweise (Workflow v1.10)

Pro Anschreiben kann die Sprache ausdrücklich gewählt werden (Deutsch, Englisch oder Automatisch). Automatisch erkennt gängige explizite Sprachanweisungen in den eigenen Hinweisen und fällt ansonsten auf die Profilsprache zurück. Die gewählte Sprache gilt für alle KI-Aufrufe und automatisch erzeugten Felder sowie den E-Mail-Entwurf; das gespeicherte Profil bleibt unverändert. Eigene Hinweise gelten für das gesamte Anschreiben, einschließlich Qualitätsprüfung und Layoutkorrektur. Gesperrte bzw. manuelle Texte werden nicht automatisch übersetzt; für die Grußformel steht ein optionales dynamisches Feld bereit. Explizit eingetragene Feldwerte behalten ihren Vorrang. Mehrdeutige Sprachanweisungen bitte mit der Sprachauswahl eindeutig festlegen. KI-Inhalte vor dem Versand prüfen. Workflow-Struktur und Credentials bleiben unverändert.
