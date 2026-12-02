from pathlib import Path
import pymupdf as p
out=Path(__file__).with_name('demo.pdf')
with p.open() as d:
    page=d.new_page(width=595,height=842)
    page.draw_rect(page.rect,color=None,fill=(.12,.16,.22))
    page.draw_rect(p.Rect(410,290,595,842),color=None,fill=(.22,.31,.38))
    def put(x,y,text,size=12,font='helv'): page.insert_text((x,y),text,fontsize=size,fontname=font,color=(1,1,1))
    put(40,55,'Alex Beispiel',24,'hebo'); put(40,82,'Bewerbung',16,'hebo')
    put(40,145,'Musterfirma GmbH'); put(40,175,'Musterstraße 1')
    put(40,235,'Sehr geehrte Damen und Herren,')
    put(40,275,'ich interessiere mich für Ihre ausgeschriebene Stelle.'); put(40,291,'Meine Erfahrung möchte ich bei Ihnen einbringen.')
    put(40,340,'Ich arbeite gerne strukturiert und im Team.'); put(40,356,'Neue Aufgaben gehe ich sorgfältig an.')
    put(435,330,'SKILLS',16,'hebo'); put(435,365,'Kommunikation'); put(435,390,'Organisation')
    put(40,430,'Mit freundlichen Grüßen'); put(40,470,'Alex Beispiel')
    d.save(out)
