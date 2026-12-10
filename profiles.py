"""Local, versioned applicant profile. No AI calls or external network access."""
import json
from typing import Annotated, Literal
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from starlette.concurrency import run_in_threadpool
from editor import atomic

router = APIRouter(prefix='/profiles', tags=['profile'])
MAX_PROFILE_BYTES = 512 * 1024
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Long = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Date = Annotated[str, StringConstraints(pattern=r'^\d{4}(?:-(?:0[1-9]|1[0-2]))?$')]
Level = Literal['beginner', 'intermediate', 'advanced', 'expert', 'unspecified']

class Record(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False)

class Personal(Record):
    first_name: Short | None = None
    last_name: Short | None = None
    profession: Short | None = None
    email: Short | None = None
    phone: Short | None = None
    address: Long | None = None
    website: Short | None = None

class Skill(Record):
    name: Short
    category: Short | None = None
    level: Level = 'unspecified'
    experience_years: Annotated[float, Field(ge=0, le=100)] | None = None
    description: Long | None = None

class Work(Record):
    employer: Short
    role: Short
    start: Date | None = None
    end: Date | None = None
    current: bool | None = None
    description: Long | None = None
    achievements: list[Long] = Field(default_factory=list, max_length=40)

class Education(Record):
    institution: Short
    qualification: Short
    start: Date | None = None
    end: Date | None = None
    description: Long | None = None

class Project(Record):
    name: Short
    description: Long | None = None
    role: Short | None = None
    status: Literal['planned','ongoing','completed','unspecified'] = 'unspecified'
    technologies: list[Short] = Field(default_factory=list, max_length=50)
    achievements: list[Long] = Field(default_factory=list, max_length=40)
    url: Short | None = None

class Certificate(Record):
    name: Short
    issuer: Short | None = None
    date: Date | None = None

class Language(Record):
    name: Short
    level: Literal['A1','A2','B1','B2','C1','C2','native','unspecified'] = 'unspecified'

class Preferences(Record):
    language: Literal['de','en'] = 'de'
    writing_style: Long | None = None
    invent_experience: Literal[False] = False

class Profile(Record):
    schema_version: Literal['1.0'] = '1.0'
    personal_information: Personal = Field(default_factory=Personal)
    summary: Long | None = None
    skills: list[Skill] = Field(default_factory=list, max_length=200)
    work_experience: list[Work] = Field(default_factory=list, max_length=100)
    education: list[Education] = Field(default_factory=list, max_length=50)
    projects: list[Project] = Field(default_factory=list, max_length=100)
    certifications: list[Certificate] = Field(default_factory=list, max_length=100)
    languages: list[Language] = Field(default_factory=list, max_length=50)
    hobbies: list[Short] = Field(default_factory=list, max_length=50)
    interests: list[Short] = Field(default_factory=list, max_length=50)
    values: list[Long] = Field(default_factory=list, max_length=30)
    preferences: Preferences = Field(default_factory=Preferences)


def profile_path():
    import server
    return server.DATA.parent / 'profiles' / 'profile.json'


def response(value, status=200):
    return JSONResponse(value, status_code=status, headers={'Cache-Control':'no-store'})


def reject_duplicate(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Doppelte JSON-Schlüssel sind nicht zulässig.')
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError('NaN und Infinity sind keine gültigen JSON-Werte.')


def validate(raw):
    try:
        data = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=reject_duplicate, parse_constant=reject_constant)
    except (UnicodeError, ValueError, RecursionError):
        raise HTTPException(422, 'Ungültiges UTF-8-JSON, doppelte Schlüssel oder zu tiefe Verschachtelung.')
    try:
        value = Profile.model_validate(data).model_dump(mode='json', exclude_none=True)
    except ValidationError as e:
        # Do not echo personal input in error responses.
        raise HTTPException(422, [{'loc':list(x['loc']), 'msg':x['msg'], 'type':x['type']} for x in e.errors(include_input=False,include_context=False,include_url=False)])
    if len(json.dumps(value,ensure_ascii=False,indent=2).encode('utf-8')) > MAX_PROFILE_BYTES:
        raise HTTPException(413, 'Das normalisierte Profil überschreitet 512 KiB.')
    # Reject contradictions instead of guessing at chronology.
    for section in ('work_experience','education'):
        for i, row in enumerate(value[section]):
            if row.get('start') and row.get('end') and row['start'][:4] > row['end'][:4]:
                raise HTTPException(422,[{'loc':[section,i,'end'],'msg':'Ende liegt vor dem Beginn.'}])
            if row.get('start') and row.get('end') and len(row['start']) == len(row['end']) == 7 and row['start'] > row['end']:
                raise HTTPException(422,[{'loc':[section,i,'end'],'msg':'Ende liegt vor dem Beginn.'}])
            if row.get('current') is True and row.get('end'):
                raise HTTPException(422,[{'loc':[section,i,'end'],'msg':'Aktuelle Station darf kein Enddatum haben.'}])
    return value


async def read_body(request):
    if request.headers.get('content-type','').split(';')[0].strip().lower() != 'application/json':
        raise HTTPException(415, 'Bitte application/json verwenden.')
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>MAX_PROFILE_BYTES:
            raise HTTPException(413,'Maximal 512 KiB pro Profil.')
    return validate(bytes(raw))


@router.get('/schema')
def schema():
    return response(Profile.model_json_schema())

@router.get('/current')
def current():
    path=profile_path()
    try:
        raw=path.read_bytes()
    except FileNotFoundError:
        return response(None)
    try:
        return response(validate(raw))
    except HTTPException:
        raise HTTPException(500,'Gespeichertes Profil ist ungültig. Bitte lokale Sicherung prüfen.')

@router.post('/validate')
async def check(request: Request):
    return response(await read_body(request))

@router.put('/current')
async def save(request: Request):
    value=await read_body(request)
    await run_in_threadpool(atomic,profile_path(),value)
    return response(value)

@router.delete('/current')
def remove():
    profile_path().unlink(missing_ok=True)
    return response({'ok':True})
