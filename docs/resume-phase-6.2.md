# Phase 6.2 – Lokale Lebenslaufklassifizierung

## Umfang

- resume_sections.py: konservative lokale Vorschläge anhand eindeutiger Überschriften, Datums-/Kontakt-/Firmen-/Abschlussmuster, expliziter Rubriken und Aufzählungen. Unbekannte Inhalte bleiben unbekannt. Keine KI und keine Netzwerkanfragen.
- Der Editor bietet bei Dokumenttyp Lebenslauf eigene Kategorien als Drag-and-Drop- und Klickwerkzeuge. Vorschläge können ausdrücklich geladen und einzeln übernommen werden; Zuweisung setzt den Block auf gesperrt. Anschreiben behalten die bestehenden Werkzeuge.
- Kategorie und Modus werden getrennt gespeichert. Nur explizit kategorisierte Tätigkeiten, Projektbeschreibungen, Kenntnisse und Kurzprofile dürfen manuell oder im Modus adapt bearbeitet werden. Bekannte Faktensignale verhindern eine Freigabe selbst bei falscher Kategorie. generate und field sind bei CVs in dieser Phase gesperrt.
- Bestehende Lebenslauf-Konfigurationen bleiben lesbar; bisher freigegebene, nicht klassifizierte Regeln müssen vor erneutem Rendern oder Speichern bestätigt bzw. gesperrt werden. Keine automatische Migration, kein Überschreiben des Originals.
- Serverseitige Prüfung bei Konfiguration, Editor-Preflight/Render und direkter PDF-Preflight/Render für als Lebenslauf gespeicherte Vorlagen.
- Reproduzierbare fiktive PDF-Tests: ein-/zweispaltig, mehrseitig, gemischte Blöcke, Zeilensplit, Aufzählungen, geschützte Inhalte, fehlende Textschicht, Legacy-Konfiguration. Der vorhandene Anschreiben-Workflow und die PDF-Geometrie bleiben unverändert.

## Grenzen

Die lokale Klassifizierung ist heuristisch, nicht vollständig. Insbesondere Namen, Arbeitgeber ohne Rechtsform, numerische oder indirekte Fakten und Texte ohne eindeutiges Muster erfordern manuelle Prüfung. Ein als Beschreibung freigegebener unbekannter Block kann Fakten enthalten. Semantische Belegprüfung, Schutz der generierten Aussagen und Konflikte mit dem Kompetenzprofil folgen in 6.3–6.5. Schrift- und komplexe Bullet-Layout-Fälle werden in 6.5 weiter untersucht. Kein OCR. In 6.2 wird keine KI-Lebenslaufgenerierung bereitgestellt; adapt ist zunächst nur eine gespeicherte Zuordnung für spätere Phasen.

## Manueller Abnahmetest

1. Entwicklungsbranch auschecken, lokale Vorschau starten. Keine produktive Datenbank oder n8n verwenden.
2. Fiktiven Lebenslauf importieren, Dokumenttyp Lebenslauf wählen, Vorschläge laden.
3. Arbeitgeber und Zeiträume zuordnen, Tätigkeiten kategorisieren und bewusst auf adapt stellen.
4. Gemischten Block per vorhandener Zeilengrenze trennen, Vorschläge neu laden; Fakten gesperrt lassen.
5. Speichern, neu laden, Zuordnungen prüfen. Testtext nur für einen freigegebenen Block verwenden und PDF-Export prüfen.
6. Ein Anschreiben laden und prüfen, dass dessen Felder, Werkzeuge und Generierung unverändert sind.

Automatisierte CI und Browser-Abnahme sind getrennt zu bestätigen.
