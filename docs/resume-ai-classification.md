# Ergänzung Phase 6.2: KI-Klassifizierung und Sammelzuordnung

Der CI-Fehler des ersten 6.2-Laufs betraf test_preconditions: Die alte Testkonfiguration enthielt Anschreiben-Felder und war als Lebenslauf nicht mehr zulässig. Der Regressionstest prüft jetzt die Ablehnung, speichert eine gültige gesperrte CV-Konfiguration und prüft dann den korrekten Dokumenttypfehler. Keine Abschwächung der Schutzregeln.

## Bedienung
Bei Lebenslauf: KI-Erkennung starten (Einwilligung), Vorschlagsliste prüfen, ausgewählte Kategorien gesammelt übernehmen. Optional bewusst die als geeignet vorgeschlagenen Beschreibungen zur späteren KI-Anpassung freigeben. Standard bleibt gesperrt. Bereits zugeordnete oder freigegebene Blöcke werden bei Sammelübernahme nicht überschrieben. Manuelle Kategorien eingeklappt; lokale Erkennung weiterhin verfügbar.

## Testeinrichtung
Separater n8n-Workflow workflows/bewerbius-resume-v1.json, GPT-6 Luna, Produktionspfad /webhook/bewerbius-resume-v1. Nur in einer isolierten Test-n8n-Instanz importieren, Header Auth (X-Bewerbius-Token) und HTTP Bearer Auth zuweisen, veröffentlichen. Standalone Compose kennt die separate URL. Für einen externen n8n-Dienst BEWERBIUS_RESUME_N8N_URL explizit setzen. Der bestehende Anschreiben-Webhook bleibt unverändert. Die automatische Installation des zusätzlichen Workflows folgt in Phase 6.4; bisheriger Bootstrap importiert nur das Anschreiben. npm run dev bleibt ohne KI-Verbindung. Für Tests mit echter KI eine isolierte Compose-Umgebung verwenden.

## Schutz und Grenzen
Lokale bekannte Faktensignale haben Vorrang. Nur lokal nicht eindeutig geschützte, technisch editierbare Textblöcke werden nach Einwilligung gesendet, keine PDF-Datei, kein Kompetenzprofil. Diese Texte können personenbezogene Angaben enthalten. 200 Kandidaten und 80.000 Zeichen pro Anfrage; Modellantwort exakt auf IDs und Kategorien validiert. Keine automatische Speicherung oder Änderung des PDF. Keine Garantie semantischer Faktenerkennung; menschliche Kontrolle und weiterführende Validierung in 6.3–6.5 erforderlich. KI-Klassifikation verändert keine Texte. Bestehende Anschreiben-Workflow-JSON bleibt unverändert. Live-n8n-Test und Browserabnahme sind offen.
