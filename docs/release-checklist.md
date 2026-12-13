# Release-Abnahme v0.5.0

Kandidat: v0.5.0-rc.1. Main und Produktivsystem werden bis zur Abnahme nicht automatisch geändert. Kein öffentlicher Release vor der Lizenzentscheidung.

## Bereits erprobt

- [x] Windows-Installation: Nutzer meldete erfolgreichen Start am 13.12.2026.
- [x] Editor-Vorschau auf Linux: Nutzer meldete erfolgreichen PDF-Import nach Poppler-Installation.
- [x] Simulierte Tests des allgemeinen Tutorials und des Editor-Tutorials erfolgreich.
- [x] Simulierte Owner-Setup-Prüfungen erfolgreich.
- [x] Installationsanleitung und vorläufige Lizenzbestandsaufnahme erstellt.

## Technische Abnahme

- [ ] Gesamte Python-Test-Suite mit Poppler und Schriften bestanden.
- [ ] n8n-Workflow-Tests mit simulierten Responses bestanden.
- [ ] Owner- und UI-Test-Suites unter echtem Node.js bestanden.
- [ ] Docker-Image aus dem Release-Branch erfolgreich gebaut.
- [ ] Vollständige Testbewerbung auf der neuen Windows-Instanz mit fiktiven Daten: Recherche, Schreiben, PDF-Layout, Ergebnisbearbeitung, Download und E-Mail.
- [ ] Neustart der Windows-Instanz: vorhandenes Konto, Daten, Workflow und Credentials bleiben erhalten.
- [ ] Fehlendes Docker und absichtlich ungültiger API-Key: verständlicher Fehler, keine Schlüssel in Ausgabe oder Git.
- [ ] Browser: beide Tutorials, Skip, Replay, Scroll/Fokus und schmale Ansicht prüfen.
- [ ] Versionsanzeige, /health und Release-Tag stimmen überein.

## Öffentliche Freigabe

- [ ] Lizenzentscheidung und sämtliche offenen Punkte in [licensing.md](licensing.md) abgeschlossen.
- [ ] Sicherheitsprüfung der gepinnten Abhängigkeiten, insbesondere n8n und Docker-Basisimage.
- [ ] Repository-Historie, Assets und Beispieldaten auf Secrets, fremde Rechte und personenbezogene Inhalte geprüft.
- [ ] Version von 0.5.0-rc.1 auf 0.5.0 setzen; Tests erneut ausführen.
- [ ] Pull Request prüfen und in main mergen.
- [ ] Release-Tag v0.5.0 am tatsächlich getesteten Merge-Commit erstellen.
- [ ] Bestehende öffentliche Repo-Sichtbarkeit und Lizenzstatus klären; erst danach regulären Release veröffentlichen.

## Hinweis

Ein erfolgreicher Setup-Lauf belegt noch nicht jeden einzelnen Punkt. Keine manuellen End-to-End- oder Lizenzprüfungen als bestanden markieren, bevor sie tatsächlich erfolgt sind.
