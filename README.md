# Bewerbius – Bewerbung in Rekordzeit

![Bewerbius – Bewerbung in Rekordzeit](docs/screenshots/cover.webp)

> **Work in Progress · Phase 4 · v0.4.8 (Entwicklungsstand)**
>
> Bewerbius befindet sich in aktiver Entwicklung. Die Dokumentation wird mit den kommenden Releases vervollständigt. Lebenslaufgenerierung und eine vollständig geführte Installation sind noch nicht verfügbar.

Bewerbius ist eine lokal betriebene Anwendung für individuelle KI-gestützte Bewerbungsanschreiben. Statt ein generisches Dokument zu erzeugen, verwendet Bewerbius eine eigene PDF-Vorlage, ein strukturiertes Kompetenzprofil und eine Stellenanzeige. Ziel ist es, die Inhalte auf die Stelle abzustimmen und das vorhandene Design zu erhalten.

## Funktionen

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

## Entwicklungsumgebung

Voraussetzungen: Docker mit Compose. Für die KI-Generierung werden zusätzlich eine eingerichtete n8n-Instanz und ein OpenAI-API-Key mit geeigneten API-Berechtigungen benötigt. API-Aufrufe können Kosten verursachen.

```bash
git clone https://github.com/aza486/bewerbius.git
cd bewerbius
docker compose up -d --build
docker compose ps
```

Oberfläche: [http://127.0.0.1:18084](http://127.0.0.1:18084). API-Dokumentation: [http://127.0.0.1:18084/docs](http://127.0.0.1:18084/docs).

Für eine vorhandene n8n-Instanz siehe [n8n und OpenAI einrichten](docs/n8n-setup.md). Die Dateien `compose.standalone.yml`, `setup-dev.ps1` und `workflows/setup-standalone.cjs` sind ein experimenteller Stand für eine separate Windows-/Docker-Entwicklungsinstallation, noch kein fertiger Installer. Die vollständige Installationsanleitung folgt.

### Tests

Für lokale Tests ohne Docker werden Python 3.13 und Poppler (`pdftotext`) benötigt; für die Workflow-Tests außerdem Node.js.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt pytest httpx
python -m pytest -q
node tests/test_workflow.cjs
```

Die letzten Erweiterungen wurden noch nicht als vollständiger Release getestet.

## Roadmap

| Phase | Stand |
| --- | --- |
| 1 – PDF-Engine | Implementiert |
| 2 – Visueller Vorlageneditor | Implementiert und erweitert |
| 3 – Kompetenzprofil | Implementiert |
| 4 – Anschreibengenerierung und Nachbearbeitung | In Entwicklung / Praxistests |
| 5 – Stellenbezogene Optimierung vorhandener Lebenslauf-PDFs | Geplant |
| Geführte Einrichtung und vollständige Dokumentation | Geplant / experimenteller Setup-Stand |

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
