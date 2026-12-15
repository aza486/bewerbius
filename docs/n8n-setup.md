# Bewerbius: vorhandenes n8n und OpenAI manuell verbinden

Diese Anleitung gilt für eine vorhandene, separat betriebene n8n-Instanz. Für den neuen Windows-Starter siehe [Installation und Betrieb](installation.md); dort werden Owner, Credentials und Workflow automatisch eingerichtet. Diese beiden Wege nicht vermischen.

## Voraussetzungen

- Vertrauenswürdige lokale Einzelplatzinstallation oder geschützter SSH-Zugriff. Die Bewerbius-Weboberfläche und PDF-API haben keine eigene Anmeldung.
- Vorhandenes n8n mit kompatiblen Node-Typen und Veröffentlichungsbefehlen; die Standalone-Installation verwendet 2.25.7.
- Eigener OpenAI-API-Key mit Abrechnung, Zugriff auf GPT-6 Luna (`gpt-6-luna`), Responses API und Websuche. ChatGPT-Abonnements enthalten keine API-Nutzung.
- Backup der bisherigen Konfiguration und n8n-Daten vor Änderungen. Lizenzbedingungen beachten.

## 1. Server konfigurieren

Im getrennten Bewerbius-Projektordner auf Linux, falls noch keine .env existiert:

~~~bash
umask 077
if [ ! -f .env ]; then
  cp .env.example .env
  sed -i "s/^BEWERBIUS_WEBHOOK_TOKEN=$/BEWERBIUS_WEBHOOK_TOKEN=$(openssl rand -hex 32)/" .env
fi
chmod 600 .env
~~~

BEWERBIUS_N8N_URL muss auf die Produktions-URL des Workflows zeigen (nicht webhook-test). Für ein lokales Docker-Netzwerk z. B. http://n8n:5678/webhook/bewerbius-v1. Hostname und Netzwerk an die vorhandene Installation anpassen. BEWERBIUS_WEBHOOK_TOKEN muss mit dem Header-Auth-Credential übereinstimmen. Schlüssel nicht in Git, Screenshots oder Chats übernehmen; OpenAI-Key nur in n8n als Credential hinterlegen.

Bei gemeinsamer Docker-Installation das Netzwerk des vorhandenen n8n ermitteln:

~~~bash
docker inspect n8n --format '{{range $name,$net := .NetworkSettings.Networks}}{{println $name}}{{end}}'
~~~

Die Beispielwerte sind hostabhängig. BEWERBIUS_N8N_NETWORK und URL entsprechend anpassen. Wenn noch kein lokales Override existiert, kann compose.n8n.yml als docker-compose.override.yml kopiert werden. Bestehende Overrides nicht überschreiben. Für ein entferntes n8n HTTPS und ein geschütztes Netzwerk verwenden. Der Backend-HTTP-Client folgt keinen Redirects.

Nur im dafür vorgesehenen Bewerbius-Projektordner starten:

~~~bash
docker compose up -d --build
~~~

Nicht auf einem ungetesteten Feature-Branch in einer produktiven Installation bauen.

## 2. Workflow v1.10 einrichten

1. workflow-Datei workflows/bewerbius-v1.json in n8n importieren. Name: Bewerbius – Anschreiben & Layoutkorrektur v1.10. Bestehende Workflows sichern. Nur einen Workflow mit dem Produktionspfad bewerbius-v1 gleichzeitig veröffentlichen.
2. In Bewerbius Webhook ein Header-Auth-Credential zuordnen. Headername X-Bewerbius-Token; Wert ist der lokale BEWERBIUS_WEBHOOK_TOKEN.
3. Ein HTTP-Bearer-Auth-Credential mit dem eigenen OpenAI-API-Key (ohne zusätzliches Bearer-Präfix) anlegen bzw. vorhandenes passendes Credential auswählen.
4. Dieses Credential in allen fünf HTTP Request Nodes auswählen:
   - 02 · Recherche-Agent + Websuche
   - 02b · PLZ-Nachrecherche (Websuche)
   - OpenAI · Anschreiben schreiben und prüfen
   - OpenAI · Betroffenen Absatz kürzen
   - OpenAI · Inhalt unabhängig prüfen
5. Workflow speichern und veröffentlichen. Produktions-URL prüfen.
6. Speicherung erfolgreicher, fehlgeschlagener und manueller Ausführungen sowie Fortschrittsdaten deaktivieren. Das Export-JSON setzt diese Werte bereits. Vorhandene Instanzeinstellungen und Backups separat prüfen.

Bei einem Update den alten Workflow mit demselben Pfad kontrolliert ablösen; nicht gleichzeitig zwei Webhooks mit identischem Pfad aktivieren. Keine persönlichen oder fremden Workflows löschen.

## 3. Prüfung

~~~bash
curl -fsS http://127.0.0.1:18084/health
curl -fsS http://127.0.0.1:18084/applications/status
~~~

Health liefert die aktuelle Backend-Version. configured:true bedeutet nur, dass Webhook-URL und Token konfiguriert sind. Erst eine vollständige Testbewerbung bestätigt die echte KI-Verbindung. Für einen lokalen PDF-Test ohne KI kann smoke_test.py mit fiktiven Beispieldaten gegen eine separate Testinstanz ausgeführt werden.

## 4. Verhalten des aktuellen Workflows

Unternehmensrecherche, gegebenenfalls Anschriften-Nachrecherche, gemeinsame Absatzplanung, Generierung und unabhängige inhaltliche Prüfung verwenden OpenAI. Die Anzahl tatsächlicher API-Aufrufe hängt von Auftrag, Recherche und Layout ab. Die Layoutkorrektur kann pro Block bis zu vier Versuche und insgesamt bis zu 20 Reparaturversuche anfordern; diese sind keine Garantie für ein passendes Layout. Bei offenen Layoutproblemen kann ein temporärer Entwurf zur manuellen Korrektur entstehen. Ein finaler Download ist erst nach erfolgreicher Prüfung möglich.

Der Forschungsagent erhält Stellenangaben; der Schreibauftrag enthält relevante Kompetenzdaten ohne separates personal_information-Objekt sowie freigegebene Originaltexte für KI-Anpassung. Freitext kann dennoch personenbezogene Angaben enthalten. Bei KI-Neugenerierung wird der Originalabsatz nicht als inhaltliche Referenz übergeben. Kontaktdaten werden lokal eingesetzt. Eigene Hinweise und Sprache gelten übergreifend; gesperrte bzw. manuelle Texte werden nicht automatisch übersetzt.

OpenAI store:false bedeutet keine reguläre Speicherung der Response zur späteren API-Abfrage, garantiert aber keine vollständige Löschung oder Zero Data Retention. Externe Dienste haben eigene Datenschutzbedingungen. Ergebnisse und Quellen vor Versand prüfen. Keine Bewerbung wird automatisch versendet.

## 5. Fehlerdiagnose

Bei 401/403 Header-Auth und OpenAI-Credentials prüfen; bei 404 Webhook-Pfad und Veröffentlichung; bei Timeout die n8n-Ausführung und API-Verbindung prüfen. Der Server wartet pro Workflow-Aufruf maximal 600 Sekunden und führt keine automatischen Transport-Retries aus.

~~~bash
docker compose logs --since 15m pdf-engine | grep 'bewerbius trace='
~~~

Die Fehler-ID aus der Oberfläche entspricht der Trace-ID. Logs vor Weitergabe auf vertrauliche Informationen prüfen. Bei echten Testbewerbungen können API-Kosten entstehen.

Ältere Workflow-Anleitungen bleiben über die Git-Historie nachvollziehbar. Diese Anleitung beschreibt v1.10; keine pauschalen Aussagen über historische Versionen auf aktuelle Releases übertragen.

## 6. Lebenslauf-Workflow v1.1 (v0.6)

Den separaten Workflow `workflows/bewerbius-resume-v1.json` importieren. Falls v1.0 bereits eingerichtet wurde, diesen sichern und deaktivieren; genau ein veröffentlichter Workflow mit Pfad `bewerbius-resume-v1`. Den bestehenden Anschreiben-Workflow unverändert lassen. Im Node Lebenslauf Webhook dasselbe Header-Auth-Credential wie beim Anschreiben auswählen, im einzigen HTTP Request Node dasselbe HTTP-Bearer-Auth-Credential. Speichern und veröffentlichen. Ausführungsspeicherung auslassen.

In der vorhandenen .env ergänzen: `BEWERBIUS_RESUME_N8N_URL=http://n8n:5678/webhook/bewerbius-resume-v1` (Host und Basis-Pfad analog zur bestehenden Anschreiben-URL; kein neuer Token nötig). Standalone Compose setzt diese URL automatisch. Backend neu bauen und `/resumes/status` prüfen; configured:true bestätigt nur die Konfiguration. KI-Erkennung und Optimierung mit fiktiven Daten testen. Beide nutzen denselben separaten CV-Webhook mit unterschiedlichen Aktionen (`classify_resume`, `optimize_resume`). Keine automatischen Änderungen an n8n-Daten durch das Backend.
