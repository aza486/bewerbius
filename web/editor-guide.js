/* Contextual template guidance. Does not read or modify PDF text, rules or profile. */
(() => {
  'use strict';
  const storageKey = 'bewerbius.editorTutorial.completed.v1';
  const byId = id => document.getElementById(id);
  const fields = [
    ['Unternehmen','Der Textblock mit dem Namen des Empfängers, z. B. Musterbau GmbH. Wird für jede Stelle ersetzt.'],
    ['Anschrift','Straße, Hausnummer, PLZ und Ort des Unternehmens. Nur den Adressblock ohne Firmennamen zuordnen.'],
    ['Unternehmen + Anschrift','Wenn Firmenname und Anschrift einen gemeinsamen Textblock bilden, dieses Werkzeug statt der beiden einzelnen Felder verwenden.'],
    ['Stellenbezeichnung','Den gesamten Betreff zuordnen, z. B. Bewerbung als Bauingenieur. Bewerbius erzeugt den passenden Betreff.'],
    ['Anrede','Die vollständige Begrüßung, z. B. Sehr geehrte Frau Muster,'],
    ['Datum','Den Textblock mit dem Bewerbungsdatum. Das Datum wird bei der Erstellung eingesetzt.'],
    ['Grußformel','Optional: z. B. Mit freundlichen Grüßen. Wird passend zur gewählten Sprache eingesetzt.'],
    ['Name','Optional: eigener Vor- und Nachname aus dem Kompetenzprofil.'],
    ['E-Mail','Optional: eigene E-Mail-Adresse aus dem Profil.'],
    ['Telefon','Optional: eigene Telefonnummer aus dem Profil.'],
    ['Adresse','Optional: eigene Anschrift aus dem Profil, nicht die Anschrift des Unternehmens.']
  ];
  const modes = [
    ['Original sperren','locked','Der ursprüngliche Text bleibt unverändert. Standard für alle Blöcke; ideal für feste Kontaktdaten, Überschriften oder eine Signatur.'],
    ['KI anpassen','adapt','Der Originalabsatz dient als inhaltliche Referenz. Die KI passt ihn mithilfe deines Profils, der Stelle und deiner Hinweise an. Gut für bestehende Erfahrungsabsätze.'],
    ['KI neu schreiben','generate','Die KI schreibt einen neuen, zur Stelle und zum Profil passenden Abschnitt. Der Originaltext wird nicht als inhaltliche Referenz übergeben; seine Layoutvorgaben bleiben maßgeblich. Gut für Einleitung oder Unternehmensbezug.'],
    ['Manuell','manual','Du legst selbst einen Ersatztext fest. Er wird gespeichert und ohne KI verwendet. Ein leerer Ersatztext entfernt den Textbereich.']
  ];
  const steps = [
    {
      anchor:'#quickFields', highlight:['#requiredFields','#quickFields'],
      title:'Pflichtbausteine zuordnen',
      text:'Bewerbius muss wissen, welche Stellen der PDF bei jeder Bewerbung automatisch ersetzt werden. Ziehe das passende Werkzeug auf den jeweiligen Textblock in der PDF-Vorschau oder in der Textbereichsliste.',
      items:[
        ['Unternehmen','z. B. Musterbau GmbH'],
        ['Anschrift','z. B. Musterstraße 1, 01234 Musterstadt'],
        ['Stellenbezeichnung','den gesamten Betreff, z. B. Bewerbung als Bauingenieur'],
        ['Anrede','z. B. Sehr geehrte Frau Muster,'],
        ['Datum','z. B. 11. Dezember 2026']
      ],
      note:'Stehen Firma und Anschrift im selben Block? Verwende stattdessen Unternehmen + Anschrift. Der Pflichtfeld-Check oberhalb der Vorschau zeigt fehlende Zuordnungen. Alternativ: Werkzeug anklicken, danach den Textblock anklicken.'
    },
    {
      anchor:'#quickModes', highlight:['#quickModes'],
      title:'Was soll die KI verändern?',
      text:'Ordne jedem Absatz den passenden Bearbeitungsmodus zu. Nicht zugeordnete Texte bleiben automatisch gesperrt.',
      items:modes.map(([label,kind,description])=>[label,description,kind]),
      note:'Die Werkzeuge legen Regeln für spätere Bewerbungen fest. Sie starten keine KI-Anfrage. Du kannst im Textbereich zusätzliche Anweisungen hinterlegen.'
    },
    {
      anchor:'.quick-assignment', highlight:['#overlays','#blocks'],
      title:'Textbereiche und Layout prüfen',
      text:'Klicke in der PDF auf einen erkannten Textblock oder wähle ihn in der Liste aus. Rechts siehst du den Originaltext, die Schrift, Zeilenzahl und die zugeordnete Regel.',
      items:[
        ['Textblock aufteilen','Wenn mehrere Inhalte zusammen erkannt wurden, kannst du einen mehrzeiligen bearbeitbaren Block an einer vorhandenen Zeilengrenze aufteilen.'],
        ['Bearbeitungsfläche','Prüfe, dass der neue Text genügend Platz hat und keine anderen Inhalte überdeckt.'],
        ['Technisch gesperrt','Nicht jeder erkannte Text ist bearbeitbar. Solche Bereiche bleiben im Original erhalten.']
      ],
      note:'Du kannst Zuordnungen jederzeit ändern oder auf Original sperren zurücksetzen. Die Original-PDF bleibt erhalten.'
    },
    {
      anchor:'.topbar', highlight:['#requiredFields','#save','#preflight'],
      title:'Vorlage speichern und testen',
      text:'Prüfe die Liste der dynamischen Pflichtfelder und speichere deine Konfiguration. Mit Layout prüfen kannst du manuelle Änderungen und eingetragene Testtexte prüfen, ohne die KI aufzurufen.',
      items:[
        ['Speichern','Die Zuordnungen werden für diese Vorlage gespeichert.'],
        ['Layout prüfen','Ein lokaler Test mit deinen Testtexten.'],
        ['Erstellen','Später gespeicherte Vorlage, Kompetenzprofil und Stellenanzeige kombinieren.']
      ],
      note:'Fehlende Pflichtfelder verhindern das Erstellen einer Bewerbung. Die Einführung ändert und speichert selbst keine Zuordnungen.'
    }
  ];
  function el(tag,text,cls){
    const node=document.createElement(tag);
    if(text!==undefined)node.textContent=text;
    if(cls)node.className=cls;
    return node;
  }
  function button(text,handler,cls){
    const node=el('button',text,cls);
    node.type='button';
    node.addEventListener('click',handler);
    return node;
  }
  function seen(){try{return localStorage.getItem(storageKey)==='1'}catch{return false}}
  function markSeen(){try{localStorage.setItem(storageKey,'1')}catch{}}
  function definitions(items){
    const dl=el('dl',undefined,'editor-guide-definitions');
    for(const [name,desc,kind] of items){
      const dt=el('dt',name);
      if(kind)dt.classList.add('editor-guide-mode',kind);
      dl.append(dt,el('dd',desc));
    }
    return dl;
  }
  function init(){
    const editor=byId('editor'), workspace=byId('templateWorkspace'), type=byId('type');
    const header=editor?.querySelector('.quick-head');
    if(!editor||!workspace||!type||!header||byId('editorGuideHelp'))return;
    let active=false,step=0,highlighted=[],pendingImport=false,finishedThisPage=seen();
    const available=()=>!editor.hidden&&!editor.inert&&!workspace.hidden;
    const bubble=el('section',undefined,'editor-guide-bubble');
    bubble.id='editorGuideBubble';
    bubble.setAttribute('role','region');
    bubble.setAttribute('aria-labelledby','editorGuideTitle');
    const top=el('div',undefined,'editor-guide-top');
    const counter=el('span',undefined,'editor-guide-counter');
    const skip=button('Überspringen',()=>stop(true,true));
    top.append(counter,skip);
    const title=el('h3');
    title.id='editorGuideTitle';
    title.tabIndex=-1;
    const content=el('div',undefined,'editor-guide-content');
    const footer=el('div',undefined,'editor-guide-footer');
    bubble.append(top,title,content,footer);

    const dialog=el('dialog',undefined,'editor-guide-dialog');
    dialog.id='editorGuideDialog';
    dialog.setAttribute('aria-labelledby','editorGuideHelpTitle');
    const dialogHead=el('div',undefined,'editor-guide-dialog-head');
    const dialogTitle=el('h2','Schnellzuordnung verstehen');
    dialogTitle.id='editorGuideHelpTitle';
    dialogHead.append(dialogTitle,button('Schließen',()=>dialog.close()));
    const dialogBody=el('div',undefined,'editor-guide-dialog-body');
    dialogBody.append(el('p','Ziehe ein Werkzeug auf einen erkannten Textblock in der PDF oder in der Textbereichsliste. Alternativ Werkzeug anklicken und dann den Block auswählen. Die Zuordnung ersetzt später den gesamten Textbereich, nicht einzelne Wörter.'),
      el('h3','Dynamische Pflichtfelder'),
      definitions(fields.slice(0,6)),
      el('p','Unternehmen + Anschrift ist eine Alternative zu Unternehmen und Anschrift. Bei getrennten Blöcken die beiden einzelnen Werkzeuge verwenden. Die Pflichtfeldanzeige prüft die Vollständigkeit.','editor-guide-note'),
      el('h3','Weitere dynamische Felder'),
      definitions(fields.slice(6)),
      el('h3','Bearbeitungsmodi'),
      definitions(modes.map(([name,kind,desc])=>[name,desc,kind])),
      el('p','Technisch gesperrte Bereiche können nicht überschrieben werden. Mehrzeilige bearbeitbare Blöcke lassen sich bei Bedarf an einer vorhandenen Zeilengrenze aufteilen. Nach der Zuordnung speichern.','editor-guide-note'));
    const dialogFooter=el('div',undefined,'editor-guide-footer');
    const replay=button('Editor-Tutorial starten',()=>{
      dialog.close(); start(true);
    },'primary');
    dialogFooter.append(replay);
    dialog.append(dialogHead,dialogBody,dialogFooter);
    document.body.append(dialog);

    const help=button('ⓘ',()=>{
      if(dialog.open)return;
      replay.disabled=type.value!=='cover_letter';
      dialog.showModal();
    },'editor-guide-help');
    help.id='editorGuideHelp';
    help.title='Schnellzuordnung und KI-Modi erklären';
    help.setAttribute('aria-label','Hilfe zur Schnellzuordnung');
    help.setAttribute('aria-haspopup','dialog');
    header.append(help);

    function clearHighlight(){
      for(const node of highlighted)node.classList.remove('editor-guide-highlight');
      highlighted=[];
    }
    function stop(complete=false,restoreFocus=false){
      const wasActive=active;
      active=false;pendingImport=false;
      clearHighlight();bubble.remove();
      if(complete){finishedThisPage=true;markSeen()}
      if(wasActive&&restoreFocus&&available())help.focus({preventScroll:true});
    }
    function show(focus=false){
      clearHighlight();
      const s=steps[step];
      const anchor=editor.querySelector(s.anchor);
      if(!anchor){stop();return}
      counter.textContent='EDITOR-EINFÜHRUNG · '+(step+1)+' / '+steps.length;
      title.textContent=s.title;
      content.replaceChildren(el('p',s.text),definitions(s.items),el('p',s.note,'editor-guide-note'));
      const prev=button('Zurück',()=>{if(step>0){step--;show(true)}});
      prev.disabled=step===0;
      const next=button(step===steps.length-1?'Fertig':'Weiter',()=>{
        if(step===steps.length-1)stop(true,true);
        else{step++;show(true)}
      },'primary');
      footer.replaceChildren(prev,next);
      anchor.insertAdjacentElement('afterend',bubble);
      for(const selector of s.highlight){
        const node=editor.querySelector(selector);
        if(node){node.classList.add('editor-guide-highlight');highlighted.push(node)}
      }
      // The guide is inline and non-modal: the tools remain usable while reading.
      const bounds=bubble.getBoundingClientRect();
      if(bounds.top<0||bounds.top>window.innerHeight-110){
        bubble.scrollIntoView({block:'start',inline:'nearest',behavior:'instant'});
      }
      if(focus)title.focus({preventScroll:true});
    }
    function start(explicit=false){
      if(!available()||type.value!=='cover_letter')return;
      if(!explicit&&(active||finishedThisPage||seen()))return;
      pendingImport=false;active=true;step=0;show(explicit);
    }
    function maybeStart(){
      if(active&&(!available()&&!editor.inert||type.value!=='cover_letter'))stop();
      if(pendingImport&&available()&&type.value==='cover_letter')start();
    }
    document.addEventListener('bewerbius:template-imported',event=>{
      if(finishedThisPage||seen())return;
      // A load can complete while the editor is still inert; wait for its
      // existing busy state to clear. Never start for a known resume.
      if(event.detail?.documentType==='resume')return;
      pendingImport=true;maybeStart();
    });
    type.addEventListener('change',()=>{
      if(type.value==='resume')stop();
      else maybeStart();
    });
    const observer=new MutationObserver(maybeStart);
    observer.observe(editor,{attributes:true,attributeFilter:['hidden','inert']});
    observer.observe(workspace,{attributes:true,attributeFilter:['hidden']});
    // Leaving or choosing another template cancels an unfinished contextual guide.
    for(const id of ['navProfile','navGenerate','delete']){
      byId(id)?.addEventListener('click',()=>stop());
    }
    byId('templates')?.addEventListener('click',()=>stop());
    document.addEventListener('keydown',event=>{
      // Existing Escape behavior for an armed quick tool takes priority.
      if(event.key==='Escape'&&active&&!dialog.open&&!event.defaultPrevented&&
         !document.querySelector('dialog[open]')){
        stop(true,true);event.preventDefault();
      }
    });
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});
  else init();
})();
