/* Isolated first-run tutorial and information dialog. No application state changes. */
(() => {
  'use strict';
  const key = 'bewerbius.onboarding.completed.v1';
  const steps = [
    {title:'Willkommen bei Bewerbius', text:'Bewerbius verbindet dein eigenes PDF-Design mit deinem Kompetenzprofil und einer Stellenanzeige. Du entscheidest, welche Texte die KI bearbeiten darf.', note:'Die Einführung lässt sich jederzeit überspringen oder über Info erneut öffnen.'},
    {title:'KI-Verbindung einrichten', text:'Starte die lokale Komplettinstallation über Start-Bewerbius.cmd. Docker Desktop muss laufen. Der Starter richtet n8n ein und fragt bei Bedarf nach deinem OpenAI-API-Key.', note:'Ein ChatGPT-Abonnement ersetzt den API-Key nicht. Bei der Nutzung können separate API-Kosten entstehen.'},
    {title:'Deine PDF als Vorlage', text:'Importiere unter Vorlagen ein textbasiertes Anschreiben. Wähle die Textblöcke aus und ordne dynamische Felder oder KI-Modi zu. Gesperrte Absätze bleiben erhalten.', note:'Beim ersten Anschreiben-Import begleitet dich eine separate Editor-Einführung. Über das Info-Symbol bei Schnellzuordnung kannst du die Werkzeuge später nachlesen und die Führung erneut starten.'},
    {title:'Dein Kompetenzprofil', text:'Importiere unter Mein Profil dein Kompetenz-JSON oder lade die leere Vorlage und den Profil-Prompt. Prüfe und speichere deine tatsächlichen Erfahrungen und Kenntnisse.', note:'Keine erfundenen Fähigkeiten, Abschlüsse oder Berufsstationen.'},
    {title:'Bewerbung erstellen', text:'Wähle unter Erstellen deine gespeicherte Anschreibenvorlage, füge die Stellenanzeige ein und ergänze bei Bedarf Hinweise oder eine andere Sprache.', note:'Prüfe anschließend PDF, recherchierte Angaben und E-Mail selbst. Bewerbius versendet keine Bewerbung automatisch.'}
  ];

  function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }
  function button(text, fn, cls) {
    const node = el('button', text, cls);
    node.type = 'button';
    node.addEventListener('click', fn);
    return node;
  }
  function remembered() {
    try { return localStorage.getItem(key) === '1'; } catch { return false; }
  }
  function remember() {
    try { localStorage.setItem(key, '1'); } catch { /* browser storage may be disabled */ }
  }

  function init() {
    const host = document.querySelector('.release-brand');
    if (!host || document.getElementById('bewerbiusInfoOpen')) return;
    let mode = 'info', step = 0, generation = 0;
    const dialog = el('dialog', undefined, 'onboarding-dialog');
    dialog.id = 'bewerbiusOnboarding';
    dialog.setAttribute('aria-labelledby', 'bewerbiusOnboardingTitle');
    const head = el('div', undefined, 'onboarding-head');
    const eyebrow = el('div', 'BEWERBIUS', 'eyebrow');
    const title = el('h2');
    title.id = 'bewerbiusOnboardingTitle';
    const copy = el('div');
    copy.append(eyebrow, title);
    const close = button('Schließen', () => dismiss());
    head.append(copy, close);
    const body = el('div', undefined, 'onboarding-body');
    const footer = el('div', undefined, 'onboarding-footer');
    dialog.append(head, body, footer);
    document.body.append(dialog);

    function dismiss() {
      if (mode === 'tutorial') remember();
      dialog.close();
    }
    dialog.addEventListener('cancel', event => { event.preventDefault(); dismiss(); });
    dialog.addEventListener('close', () => { generation++; });

    function tutorial() {
      mode = 'tutorial';
      generation++;
      close.textContent = 'Überspringen';
      const current = steps[step];
      title.textContent = current.title;
      body.replaceChildren();
      const progress = el('progress');
      progress.max = steps.length;
      progress.value = step + 1;
      progress.setAttribute('aria-label', 'Fortschritt der Einführung');
      body.append(el('p', 'Schritt ' + (step + 1) + ' von ' + steps.length, 'onboarding-counter'),
        progress, el('p', current.text), el('p', current.note, 'onboarding-note'));
      const prev = button('Zurück', () => { if (step > 0) { step--; tutorial(); } });
      prev.disabled = step === 0;
      const next = button(step === steps.length - 1 ? 'Loslegen' : 'Weiter', () => {
        if (step === steps.length - 1) dismiss();
        else { step++; tutorial(); }
      }, 'primary');
      footer.replaceChildren(prev, next);
      if (dialog.open) next.focus();
    }

    async function info() {
      mode = 'info';
      const request = ++generation;
      close.textContent = 'Schließen';
      title.textContent = 'Über Bewerbius';
      body.replaceChildren();
      const version = el('p', 'Version: ' + (document.querySelector('.version')?.textContent.trim() || 'nicht bekannt'), 'onboarding-counter');
      const status = el('p', 'Lokale Konfiguration wird geprüft …', 'onboarding-note');
      status.setAttribute('role','status');
      const copyright = el('p', undefined, 'onboarding-copyright');
      const link = el('a', 'Daniel Podjapolski · GitHub (aza486)');
      link.href = 'https://github.com/aza486';
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      copyright.append(document.createTextNode('© 2026 '), link);
      const project = el('a', 'Bewerbius auf GitHub');
      project.href = 'https://github.com/aza486/bewerbius';
      project.target = '_blank';
      project.rel = 'noopener noreferrer';
      body.append(version, copyright, project, el('h3', 'Wichtige Hinweise'),
        el('p', 'Bewerbius ist eine lokal betriebene Anwendung. Vorlagen, Profil und hochgeladene Schriften bleiben lokal gespeichert. Bei der Erstellung werden ausgewählte Daten an n8n und OpenAI übermittelt.'),
        el('p', 'API-Nutzung kann Kosten verursachen. Prüfe KI-Texte, Adressen, Quellen und Layout vor dem Versand. Die Anwendung versendet nichts automatisch.'),
        el('p', 'Die Anwendung besitzt keine eigene Nutzeranmeldung. Nicht öffentlich im Internet freigeben. Docker und n8n müssen für die lokale Komplettinstallation laufen.'),
        status);
      footer.replaceChildren(button('Tutorial wiederholen', () => { step = 0; tutorial(); }, 'primary'));
      if (!dialog.open) dialog.showModal();
      try {
        const [health, config] = await Promise.all([
          fetch('/health', {cache:'no-store'}),
          fetch('/applications/status', {cache:'no-store'})
        ]);
        if (!health.ok || !config.ok) throw Error('status');
        const [h, c] = await Promise.all([health.json(), config.json()]);
        if (request !== generation || mode !== 'info' || !dialog.open) return;
        if (typeof h.version === 'string') version.textContent = 'Version: v' + h.version + (Number.isInteger(h.phase) ? ' · Phase ' + String(h.phase).padStart(2,'0') : '');
        status.textContent = c.configured === true
          ? 'Webhook-Adresse und Token konfiguriert. Das bestätigt noch keinen erfolgreichen KI-Aufruf.'
          : 'KI-Verbindung nicht konfiguriert. Starte die lokale Einrichtung oder prüfe deine bestehende n8n-Anbindung.';
      } catch {
        if (request === generation && mode === 'info' && dialog.open) status.textContent = 'Lokaler Status konnte nicht gelesen werden.';
      }
    }

    const open = button('Info', info, 'onboarding-info-button');
    open.id = 'bewerbiusInfoOpen';
    open.setAttribute('aria-haspopup','dialog');
    host.append(open);
    if (!remembered()) {
      step = 0;
      tutorial();
      dialog.showModal();
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, {once:true});
  else init();
})();
