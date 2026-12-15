"""Conservative, local CV block suggestions. Not a semantic proof of facts."""
import re
from typing import Literal, get_args

ResumeCategory = Literal[
    'unknown', 'heading', 'personal', 'period', 'employer', 'role',
    'education', 'certification', 'language', 'mixed', 'experience',
    'project', 'skills', 'summary',
]
CATEGORIES = frozenset(get_args(ResumeCategory))
EDITABLE = frozenset(('experience', 'project', 'skills', 'summary'))
HEADINGS = {
    'lebenslauf', 'curriculum vitae', 'cv', 'berufserfahrung', 'beruflicher werdegang',
    'experience', 'work experience', 'professional experience', 'ausbildung',
    'education', 'studium', 'kenntnisse', 'skills', 'kompetenzen', 'it-kenntnisse',
    'projekte', 'projects', 'zertifikate', 'certifications', 'sprachen', 'languages',
    'kurzprofil', 'profil', 'profile', 'summary', 'kontakt', 'contact',
    'persönliche daten', 'personal details', 'weiterbildung', 'interessen',
}
DATE = re.compile(r'\b(?:19|20)\d{2}\b|\b(?:0?[1-9]|1[0-2])[./-]\d{2,4}\b|\b(?:heute|present|seit)\b', re.I)
CONTACT = re.compile(r'@|https?://|www\.|\b(?:telefon|tel\.|phone|e-mail|geburtsdatum|date of birth|anschrift|address)\b|(?:\+\d{1,3}|\b0\d{2,4})[ ()/-]*\d(?:[ ()/-]*\d){5,}', re.I)
EMPLOYER = re.compile(r'\b(?:gmbh|ug|ag|kg|ohg|gbr|ltd|inc|llc|corp|plc)\b', re.I)
EDUCATION = re.compile(r'\b(?:bachelor|master|diplom|abitur|universität|hochschule|university|b\.\s?(?:sc|eng|a)\.?|m\.\s?(?:sc|eng|a)\.?)\b', re.I)
LEVEL = re.compile(r'\b(?:[ABC][12]|muttersprache|native speaker|fließend|fluent|grundkenntnisse|expertenkenntnisse|advanced|beginner|intermediate)\b', re.I)
CERT = re.compile(r'\b(?:zertifikat|zertifizierung|certified|certificate|certification)\b', re.I)
ROLE = re.compile(r'^(?:senior |junior )?(?:bauingenieur(?:in)?|softwareentwickler(?:in)?|projektleiter(?:in)?|software engineer|developer|project manager|designer|grafikdesigner(?:in)?|mediendesigner(?:in)?)(?:\s*\(m/w/d\))?$', re.I)
BULLET = re.compile(r'^\s*(?:[•●▪◦‣–-]|\d+[.)])\s+')
SKILLS = re.compile(r'^(?:skills|kenntnisse|kompetenzen|technologien|tools|software)\s*:', re.I)
SUMMARY = re.compile(r'^(?:kurzprofil|summary|profil|profile)\s*:', re.I)

def suggest_category(text):
    """Only high-signal patterns; unknown is intentionally common."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return 'unknown'
    joined = '\n'.join(lines)
    if len(lines) == 1 and lines[0].rstrip(':').casefold() in HEADINGS:
        return 'heading'
    flags = set()
    for category, pattern in (
        ('period', DATE), ('personal', CONTACT), ('employer', EMPLOYER),
        ('education', EDUCATION), ('language', LEVEL), ('certification', CERT),
    ):
        if pattern.search(joined):
            flags.add(category)
    if any(ROLE.fullmatch(line) for line in lines):
        flags.add('role')
    if flags:
        if len(flags) != 1 or len(lines) > 1 or any(BULLET.match(line) for line in lines):
            return 'mixed'
        category = next(iter(flags))
        # A long single-line fact plus prose is not safely separable.
        if len(joined) > 100:
            return 'mixed'
        return category
    if len(lines) > 1 and any(line.rstrip(':').casefold() in HEADINGS for line in lines):
        return 'mixed'
    if all(BULLET.match(line) for line in lines):
        return 'experience'
    if SKILLS.match(joined):
        return 'skills'
    if SUMMARY.match(joined):
        return 'summary'
    return 'unknown'

def permits_edit(category, mode, text):
    if mode == 'locked':
        return True
    # Explicit human categorization is necessary, never sufficient for known facts.
    detected = suggest_category(text)
    return category in EDITABLE and mode in ('manual', 'adapt') and detected in EDITABLE | {'unknown'}

def suggestions(analysis):
    result = []
    for page in analysis['pages']:
        for block in page['blocks']:
            category = suggest_category(block['text'])
            result.append({
                'block_id': block['id'],
                'category': category,
                'editable_candidate': bool(block['editable'] and category in EDITABLE),
            })
    return result
