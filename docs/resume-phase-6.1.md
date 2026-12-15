# Phase 6.1 – Bestandsanalyse Lebenslaufoptimierung

Stand: 15. Dezember 2026. Geprüfte Basis: v0.5.0, Commit 359c20d1d0123cbecf1feda0f4ba8ead62b9d006. Dies ist eine statische Quellcodeanalyse und ein Architekturvorschlag, kein Nachweis einer implementierten oder praktisch abgenommenen Lebenslauffunktion.

## Umfang v0.6.0

Vorhandene textbasierte Lebenslauf-PDFs stellenbezogen optimieren. Original-PDF, Seitenanzahl, Positionen, Schriftbild, geschützte Fakten und nicht freigegebene Inhalte erhalten. Der Nutzer ordnet Bereiche zu und bestätigt Änderungen. Keine automatische Löschung, Verschiebung oder Erfindung von Stationen. Kein OCR, kein neues Seitenlayout und keine mitgelieferten Designs in 0.6.0. Dynamische Lebenslauf- und Anschreibenerstellung mit eigener kleiner Vorlagenauswahl folgt in 0.7.0.

## Ist-Zustand

| Komponente | Bestand | Konsequenz |
| --- | --- | --- |
| pdf_engine.py | analyze/discover erkennen geometrische Blöcke, Fonts, Seiten und Flächen. Mehrseitige PDFs (1–20 Seiten, 20 MiB), Zeilensplits, measure_candidates und render sind vorhanden. render schützt unveränderte Glyphen, Grafiken und Bilder. | Wiederverwenden. Grenzen: Scan-/Pfadtext, gedrehte Seiten, versteckte Textschichten und verschiedene gemischte Textbereiche sind nicht unterstützt bzw. gesperrt. |
| editor.py | Configuration unterstützt resume. Rule kennt locked/manual/field/adapt/generate. Nicht zugeordnete Blöcke sind gesperrt. FIELDS und readiness sind auf Anschreiben ausgerichtet; für resume fehlen spezifische Anforderungen. Splits trennen ganze Zeilen, nicht beliebige Teile einer Zeile. | CV-spezifische semantische Zuordnung und serverseitige Validierung ergänzen, alte Konfigurationen kompatibel halten. |
| profiles.py | Profil 1.0 enthält Skills, Arbeitgeber, Rollen, Zeiträume, Ausbildung, Projekte, Zertifikate, Sprachen und persönliche Angaben. Strikte Validierung; keine externen Aufrufe. | Profil als zusätzliche bestätigte Faktenquelle nutzen, PDF als Ausgangsdokument. Widersprüche niemals automatisch auflösen. |
| applications.py | generate_application lehnt resume ab. /applications/status meldet cover_letter. Recherche, Pflichtfelder, Anrede, E-Mail, Abschnittsrollen und Reparatur sind anschreibenspezifisch. Der bestehende Pfad hat BUSY, begrenzte Payloads, validierte Block-IDs, kontrollierten Renderprozess und temporäre Ergebnisentwürfe. | Separaten Resume-Pfad planen; gemeinsame primitives gezielt wiederverwenden, bestehende Anschreiben-API unverändert lassen. Gemeinsame Nebenläufigkeits- und Ressourcenlimits beachten. |
| web/app.js | Dokumenttyp Lebenslauf, visuelle Blockauswahl, Drag-and-Drop, Split, Preflight und Render existieren; Feldliste ist für Anschreiben. | Kontextabhängige CV-Werkzeuge ergänzen. |
| web/application.js | Vorlagenauswahl filtert auf cover_letter; Ergebnisansicht ist mit Anschreiben und E-Mail verbunden. | Eigenen CV-Ablauf mit Vorschau, Freigabe und Export ergänzen. |
| workflows/bewerbius-v1.json | Anschreiben-Workflow mit GPT-6 Luna, Unternehmensrecherche, Adressrecherche, Schreiben, Review und Korrektur. | Separater CV-Workflow geplant, ohne Adress-/Anrederecherche. Bestehende Credentials nur kontrolliert wiederverwenden; Standalone-Installer und bestehende Installationen später berücksichtigen. |
| tests/test_editor.py | Dokumenttyp resume ist bereits in Speicher-/Kompatibilitätstests abgedeckt. | CV-spezifische Test-PDFs und Regressionstests ergänzen. |

## Vorgeschlagene fachliche Regeln

- Geometrische PDF-Blöcke sind keine semantischen Lebenslaufabschnitte. Kategorie und Bearbeitungsrecht getrennt modellieren. Vorschläge bleiben bis zur Nutzerbestätigung unverbindlich.
- Standardmäßig alle Blöcke gesperrt. Arbeitgeber, Rollen, Daten, Abschlüsse, Zertifikate, Kontaktdaten und Kompetenzniveaus nicht automatisch umschreiben. Bei gemischten Blöcken zunächst ganze Zeilen trennen; nicht sicher trennbare Faktenblöcke bleiben gesperrt. Keine angebliche Faktengarantie allein durch einen Prompt.
- Freigegebene Tätigkeitsbeschreibungen, Projekterläuterungen, Kurzprofile und belegte Skills dürfen passend zur Stelle redaktionell überarbeitet werden. Neue Behauptungen nur aus bestätigten Quellen und nach nachvollziehbarer Prüfung; nicht belegbare Ergänzungen als Vorschlag statt als fertigen PDF-Inhalt ausgeben.
- Bei Widerspruch zwischen PDF und Kompetenzprofil explizit nachfragen bzw. als Konflikt anzeigen. Keine stillen Änderungen von Stationen oder Zeiträumen.
- Mehrspaltige CVs, Aufzählungszeichen, Einzüge und Abstände separat testen. Die Anschreiben-Logik erzwingt exakte Originalzeilenzahl und normalisiert KI-Text zu einem Absatz. Für CVs ist das kein allgemeingültiger Vertrag: strukturierte Zeilen und Aufzählungen erhalten, sichere Flächen einhalten, keine Füllsätze. Kein Überlauf im finalen PDF.
- KI erhält nur erforderliche freigegebene Inhalte und Belege nach Einwilligung; der Ausschluss des Profilobjekts personal_information allein entfernt keine personenbezogenen Daten aus Freitext. Keine vollständige PDF oder gesperrte Daten unnötig an OpenAI senden. KI-Ausgaben gelten als unvertrauenswürdig.

## Zielarchitektur (Vorschlag)

Vorhandene PDF-Analyse und Vorlageneditor → CV-Bereichszuordnung und Schutzregeln → lokale Auswahl der belegten Fakten und freigegebenen Blöcke → eigener CV-Workflow (Relevanz, redaktionelle Anpassung, strukturierte Antwort) → serverseitige Validierung und Layoutprüfung → Ergebnisvorschau und explizite Freigabe → PDF-Export.

Vorschlag für getrennte Module: resumes.py, web/resume.js, workflows/bewerbius-resume-v1.json; genaue API und Schema erst in den folgenden Phasen festlegen. Kein Umbau des bestehenden Anschreiben-Workflows in Phase 6.1.

## Phase 6.2 – Nächste Umsetzung

1. Reproduzierbare fiktive CV-Fixtures erstellen: einspaltig, zweispaltig, mehrseitig, Bulletpoints, gemischte Fakten-/Beschreibungstexte, fehlende Schrift und nicht unterstützte Scan-PDF.
2. Bestehende Blockerkennung anhand dieser Fixtures testen. Keine Änderung der stabilen Block-IDs bestehender Anschreibenvorlagen.
3. CV-Kategorien und Bearbeitungsregeln definieren; zunächst konservative lokale Vorschläge und manuelle Zuordnung. Gesperrte Bereiche bleiben gesperrt, auch bei unbekannter Kategorie.
4. Abwärtskompatible Konfiguration und UI nur für document_type=resume entwickeln.
5. Tests: Persistenz, Kategorie-/Modusvalidierung, gemischte Blöcke, Splits, mehrseitige Layouts, unveränderte geschützte Inhalte und Anschreiben-Regression. Noch keine kostenpflichtigen KI-Aufrufe.

## Weitere Phasen

- 6.3: Relevanzanalyse und nachvollziehbare Faktenbelege.
- 6.4: CV-Workflow und kontrollierter Transport/Installer-Integration.
- 6.5: Faktenschutz, Validierung und CV-spezifische Layoutreparatur.
- 6.6: Ergebnisbearbeitung, Freigabe und PDF-Export.
- 6.7: Vollständige Regression, isolierte E2E-Abnahme, Version 0.6.0.

Phase 6.1 ändert ausschließlich dieses Dokument. Laufzeittests und reale Layout-Fallstudien sind Teil der nächsten Phase.
