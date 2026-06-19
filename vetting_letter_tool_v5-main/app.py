"""
app.py — Vetting Letter Tool server
Fixes applied:
  1. DOCX formatting corrected (font, layout, appendix)
  2. Re-generating same iteration updates instead of duplicating
  3. Multi-app: edit/delete project
  4. DOCX returned as browser download (no local storage)
  5. Mitigated observations locked in UI
  6. History matrix deduplicated per iteration
  7. Guided step-by-step UI
"""
from __future__ import annotations

import html as html_mod
import io
import json
import os
import shutil
import sys
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

from jinja2 import Environment, FileSystemLoader, select_autoescape


# ── Tiny multipart parser (no cgi dependency) ──────────────────

class UploadedFile:
    def __init__(self, filename: str, raw: bytes):
        self.filename = filename
        self.file = io.BytesIO(raw)


class FormData(dict):
    def add(self, name: str, value):
        if name in self:
            cur = self[name]
            if isinstance(cur, list):
                cur.append(value)
            else:
                self[name] = [cur, value]
        else:
            self[name] = value

    def getfirst(self, name: str, default: str = '') -> str:
        value = self.get(name, default)
        if isinstance(value, list):
            value = value[0] if value else default
        if isinstance(value, UploadedFile):
            return default
        return value if isinstance(value, str) else default


# ── Imports from project ────────────────────────────────────────

from db import (
    DEFAULT_SETTINGS,
    connect,
    delete_observation,
    delete_project,
    get_letter_relations,
    get_letter_observations,
    get_next_iteration,
    get_observation,
    get_observation_images,
    get_project_by_id,
    get_project_by_key,
    get_project_history_matrix,
    get_project_letters,
    get_letter_observation_images,
    get_mitigated_obs_ids_for_project,
    init_db,
    list_observations,
    list_projects,
    replace_observation_images,
    save_letter_images,
    save_letter_observations,
    save_letter_relations,
    save_letter_styles,
    save_settings,
    set_settings,
    update_project,
    upsert_letter,
    upsert_observation,
    upsert_project,
)
from docx_engine import generate_docx_from_letter
from utils import (
    appendices_label,
    clamp_float,
    clamp_int,
    safe_filename,
    safe_json_loads,
    sanitize_and_save_image,
    slugify,
    today_text,
)

ROOT         = Path(__file__).resolve().parent
TEMPLATE_PATH = ROOT / 'template' / 'Application Vetting Letter Format.docx'
UPLOADS_DIR  = ROOT / 'uploads'
LOG_DIR      = ROOT / 'logs'
TEMPLATES_DIR = ROOT / 'templates'
STATIC_DIR   = ROOT / 'static'

import json as _json
env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(['html', 'xml'])
)
env.filters['tojson'] = lambda v, **kw: _json.dumps(v, ensure_ascii=False)
env.filters['urlencode'] = lambda v: __import__('urllib.parse', fromlist=['quote']).quote(str(v or ''))


def log(message: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with (LOG_DIR / 'app.log').open('a', encoding='utf-8') as f:
        f.write(f'{today_text()} | {message}\n')


# ── Form helpers ────────────────────────────────────────────────

def _str(form, name: str, default: str = '') -> str:
    value = form.get(name, default)
    if isinstance(value, list):
        value = value[0] if value else default
    if isinstance(value, UploadedFile):
        return default
    return (value or '').strip() if isinstance(value, str) else default


def _list(form, name: str) -> list[str]:
    items = form.get(name, [])
    if not isinstance(items, list):
        items = [items]
    out = []
    for item in items:
        if isinstance(item, UploadedFile):
            continue
        v = (item or '').strip()
        if v:
            out.append(v)
    return out


def _files(form, name: str) -> list[UploadedFile]:
    items = form.get(name, [])
    if not isinstance(items, list):
        items = [items]
    return [i for i in items if isinstance(i, UploadedFile)]


# ── Multipart parser ────────────────────────────────────────────

def parse_multipart(handler: BaseHTTPRequestHandler) -> FormData:
    import re
    content_type = handler.headers.get('Content-Type', '')
    content_length = int(handler.headers.get('Content-Length', '0') or '0')
    raw = handler.rfile.read(content_length) if content_length else b''
    data = FormData()
    if content_type.startswith('multipart/form-data'):
        m = re.search(r'boundary=([^;]+)', content_type)
        if not m:
            return data
        boundary = m.group(1).strip().strip('"')
        delimiter = ('--' + boundary).encode()
        parts = raw.split(delimiter)
        for part in parts:
            part = part.strip()
            if not part or part == b'--':
                continue
            if part.startswith(b'--'):
                part = part[2:]
            header_blob, sep, payload = part.partition(b'\r\n\r\n')
            if not sep:
                continue
            headers = header_blob.decode('utf-8', errors='ignore').split('\r\n')
            name = filename = None
            for hdr in headers:
                nm = re.search(r'name="([^"]+)"', hdr)
                if nm:
                    name = nm.group(1)
                fm = re.search(r'filename="([^"]*)"', hdr)
                if fm:
                    filename = os.path.basename(fm.group(1))
            if not name:
                continue
            if payload.endswith(b'\r\n'):
                payload = payload[:-2]
            if filename:
                data.add(name, UploadedFile(filename, payload))
            else:
                data.add(name, payload.decode('utf-8', errors='ignore'))
        return data
    qs = parse_qs(raw.decode('utf-8', errors='ignore'), keep_blank_values=True)
    for k, vals in qs.items():
        data[k] = vals[0] if len(vals) == 1 else vals
    return data


# ── Context builder ─────────────────────────────────────────────

def _load_defaults() -> dict:
    s = DEFAULT_SETTINGS.copy()
    return {
        'project_name': s.get('project_name', 'WebApp Testing Project'),
        'iteration_number': '',
        'tele_number': s.get('tele_number', '000000'),
        'branch_name': s.get('branch_name', 'Name of Branch'),
        'apartment': s.get('apartment', 'Appartment'),
        'building': s.get('building', 'Building'),
        'city': s.get('city', 'City'),
        'pin': s.get('pin', 'pin number'),
        'letter_number': s.get('letter_number', 'Letter number'),
        'letter_date': today_text(),
        'app_name': s.get('app_name', 'APP NAME'),
        'responsible_person': s.get('responsible_person', 'Name of the responsible person'),
        'designation': s.get('designation', 'Designation'),
        'appointment': s.get('appointment', 'Appointment'),
        'receivers': ['Receiver Branch 1', 'Receiver Branch 2'],
        'copytos': ['Branch 1', 'Branch 2'],
        'references': ['Previous Letter 1 with date.'],
        'body_paragraphs': ['Para graph of 50 words.'],
        'chronology': [],
    }


def _fetch_latest_snapshot(project_id: int | None) -> dict | None:
    if not project_id:
        return None
    letters = get_project_letters(project_id)
    if not letters:
        return None
    latest = letters[-1]
    rel = get_letter_relations(latest['id'])
    obs = []
    for row in get_letter_observations(latest['id']):
        imgs = [dict(img) for img in get_letter_observation_images(row['id'])]
        obs.append({
            'id': int(row['observation_id']),
            'title': row['title'],
            'description': row['description'],
            'status': row['status'],
            'include_appendix': bool(row['include_appendix']),
            'appendix_label': row['appendix_label'],
            'images': imgs,
            'order_index': int(row['order_index']),
        })
    return {
        'letter': dict(latest),
        'recipients': [r['branch_name'] for r in rel['recipients']],
        'copytos': [r['branch_name'] for r in rel['copytos']],
        'body_paragraphs': [r['body_text'] for r in rel['body_paragraphs']],
        'references': [r['ref_text'] for r in rel['reference_letters']],
        'chronology': [{'event_date': r['event_date'], 'activity': r['activity']} for r in rel['chronology']],
        'observations': obs,
    }


def build_context(message='', error='', selected_project_name: str | None = None) -> dict:
    from db import get_settings as db_get_settings
    settings = db_get_settings()
    project_name = selected_project_name or settings.get('project_name', 'WebApp Testing Project')
    project_key = slugify(project_name)
    project = get_project_by_key(project_key)
    project_id = project['id'] if project else None

    history = get_project_history_matrix(project_id) if project_id else {'letters': [], 'rows': []}
    snapshot = _fetch_latest_snapshot(project_id)
    defaults = _load_defaults()
    mitigated_ids: set[int] = get_mitigated_obs_ids_for_project(project_id) if project_id else set()

    next_iter = (history['letters'][-1]['iteration_no'] + 1) if history['letters'] else 1

    if snapshot:
        snap_letter = snapshot['letter']
        defaults.update({
            'project_name': project_name,
            'iteration_number': str(snap_letter['iteration_no'] + 1),
            'tele_number': snap_letter['tele_number'],
            'branch_name': snap_letter['branch_name'],
            'apartment': snap_letter['apartment'],
            'building': snap_letter['building'],
            'city': snap_letter['city'],
            'pin': snap_letter['pin'],
            'letter_number': snap_letter['letter_number'],
            'letter_date': today_text(),
            'app_name': snap_letter['app_name'],
            'responsible_person': snap_letter['responsible_person'],
            'designation': snap_letter['designation'],
            'appointment': snap_letter['appointment'],
            'receivers': snapshot['recipients'] or defaults['receivers'],
            'copytos': snapshot['copytos'] or defaults['copytos'],
            'references': snapshot['references'] or defaults['references'],
            'body_paragraphs': snapshot['body_paragraphs'] or defaults['body_paragraphs'],
            'chronology': snapshot['chronology'],
        })

    all_observations = [dict(o) for o in list_observations()]
    snap_obs = snapshot['observations'] if snapshot else []
    snap_map = {int(o['id']): o for o in snap_obs}
    ordered_ids = ([int(o['id']) for o in snap_obs] +
                   [int(o['id']) for o in all_observations if int(o['id']) not in snap_map])
    selected_obs = []
    for idx, obs_id in enumerate(ordered_ids, start=1):
        src = snap_map.get(obs_id)
        base = next((o for o in all_observations if int(o['id']) == obs_id), None)
        if not base:
            continue
        is_mitigated = obs_id in mitigated_ids
        selected_obs.append({
            'id': int(base['id']),
            'title': base['title'],
            'description': base['description'],
            'category': base['category'],
            'status': src['status'] if src else ('mitigated' if is_mitigated else 'open'),
            'include_appendix': bool(src['include_appendix']) if src else True,
            'appendix_label': src['appendix_label'] if src else '',
            'images': src['images'] if src else [],
            'order_index': idx,
            'is_mitigated': is_mitigated,
        })

    template = env.get_template('index.html')
    html = template.render(
        message=message,
        error=error,
        settings=defaults,
        observations=all_observations,
        selected_observations=selected_obs,
        projects=list_projects(),
        history=history,
        project_name=project_name,
        project_key=project_key,
        project=project,
        next_iteration=next_iter,
        mitigated_ids=list(mitigated_ids),
    )
    return {'html': html}


# ── HTTP Handler ────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):
    server_version = 'VettingLetterTool/3.0'

    def log_message(self, fmt, *args):
        log(fmt % args)

    def send_html(self, body: str, status: int = 200):
        data = body.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_bytes(self, data: bytes, content_type: str, filename: str):
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Disposition',
                         f'attachment; filename="{filename}"')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def send_file(self, path: Path, content_type: str, download: bool = False):
        data = path.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        if download:
            self.send_header('Content-Disposition',
                             f'attachment; filename="{path.name}"')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, location: str):
        self.send_response(303)
        self.send_header('Location', location)
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        # ── Home ──
        if path == '/':
            msg = unquote(qs.get('msg', [''])[0])
            err = unquote(qs.get('err', [''])[0])
            project = qs.get('project', [''])[0] or None
            ctx = build_context(msg, err, project)
            self.send_html(ctx['html'])
            return

        # ── Static files ──
        if path.startswith('/static/'):
            fname = unquote(path.split('/static/', 1)[1])
            fpath = (STATIC_DIR / fname).resolve()
            if not fpath.exists() or not str(fpath).startswith(str(STATIC_DIR.resolve())):
                self.send_error(404)
                return
            ct = {'css': 'text/css', 'js': 'application/javascript'}.get(
                fpath.suffix.lstrip('.'), 'application/octet-stream')
            self.send_file(fpath, ct)
            return

        # ── Uploaded images (thumbnails in UI) ──
        if path.startswith('/uploads/'):
            fname = unquote(path.split('/uploads/', 1)[1])
            fpath = (UPLOADS_DIR / fname).resolve()
            if not fpath.exists() or not str(fpath).startswith(str(UPLOADS_DIR.resolve())):
                self.send_error(404)
                return
            self.send_file(fpath, 'image/png')
            return

        self.send_error(404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            # ── Save observation ──
            if path == '/observation/save':
                form = parse_multipart(self)
                obs_id_raw = _str(form, 'obs_id')
                title = _str(form, 'title')
                description = _str(form, 'description')
                category = _str(form, 'category') or 'General'
                active = _str(form, 'active') in {'1', 'on', 'true', 'yes'}
                sort_order = clamp_int(_str(form, 'sort_order'), 0, 1)
                if not title:
                    raise ValueError('Observation title is required.')
                obs_pk = int(obs_id_raw) if obs_id_raw.isdigit() else None
                obs_pk = upsert_observation(obs_pk, title, description, category, active, sort_order)
                lib_files = _files(form, 'obs_images')
                if lib_files:
                    records = []
                    for idx, f in enumerate(lib_files, 1):
                        raw = f.file.read()
                        if not raw:
                            continue
                        ext = Path(safe_filename(f.filename)).suffix.lower()
                        if ext not in {'.png', '.jpg', '.jpeg', '.webp'}:
                            raise ValueError('Only PNG/JPG/JPEG/WEBP allowed.')
                        dest_dir = UPLOADS_DIR / 'observations' / f'obs_{obs_pk}'
                        dest_dir.mkdir(parents=True, exist_ok=True)
                        dest = dest_dir / f'{idx}_{uuid.uuid4().hex}.png'
                        meta = sanitize_and_save_image(raw, dest, max_width=1600)
                        records.append({
                            'file_path': str(dest), 'original_name': safe_filename(f.filename),
                            'mime_type': 'image/png', 'file_size': len(raw),
                            'width': meta['width'], 'height': meta['height'],
                            'mode': _str(form, 'obs_img_mode') or 'auto',
                            'manual_width': clamp_float(_str(form, 'obs_img_width'), 6.5, 1, 12),
                            'manual_height': clamp_float(_str(form, 'obs_img_height'), 3.5, 1, 12),
                        })
                    if records:
                        replace_observation_images(obs_pk, records)
                proj = _str(form, 'current_project')
                suffix = f'&project={quote(proj)}' if proj else ''
                self.redirect(f'/?msg={quote("Observation saved.")}{suffix}')
                return

            # ── Delete observation ──
            if path == '/observation/delete':
                form = parse_multipart(self)
                obs_id = clamp_int(_str(form, 'obs_id'), 0, 1)
                if obs_id <= 0:
                    raise ValueError('Invalid observation id.')
                delete_observation(obs_id)
                proj = _str(form, 'current_project')
                suffix = f'&project={quote(proj)}' if proj else ''
                self.redirect(f'/?msg={quote("Observation deleted.")}{suffix}')
                return

            # ── Bulk delete observations ──
            if path == '/observation/delete_bulk':
                form = parse_multipart(self)
                ids_raw = _list(form, 'obs_ids')
                deleted = 0
                for raw_id in ids_raw:
                    oid = clamp_int(raw_id, 0, 1)
                    if oid > 0:
                        delete_observation(oid)
                        deleted += 1
                proj = _str(form, 'current_project')
                suffix = f'&project={quote(proj)}' if proj else ''
                msg = f'{deleted} observation(s) deleted.' if deleted else 'Nothing selected.'
                self.redirect(f'/?msg={quote(msg)}{suffix}')
                return

            # ── Edit project ──
            if path == '/project/edit':
                form = parse_multipart(self)
                project_id = clamp_int(_str(form, 'project_id'), 0, 1)
                if project_id <= 0:
                    raise ValueError('Invalid project id.')
                new_name = _str(form, 'project_name')
                new_app = _str(form, 'app_name')
                new_branch = _str(form, 'branch_name')
                if not new_name:
                    raise ValueError('Project name is required.')
                update_project(project_id, new_name, new_app, new_branch)
                self.redirect(f'/?msg={quote("Project updated.")}&project={quote(new_name)}')
                return

            # ── Delete project ──
            if path == '/project/delete':
                form = parse_multipart(self)
                project_id = clamp_int(_str(form, 'project_id'), 0, 1)
                if project_id <= 0:
                    raise ValueError('Invalid project id.')
                delete_project(project_id)
                self.redirect(f'/?msg={quote("Project deleted.")}')
                return

            # ── Generate DOCX ──
            if path == '/generate':
                form = parse_multipart(self)
                project_name = _str(form, 'project_name') or 'WebApp Testing Project'
                project_key = slugify(project_name)
                app_name = _str(form, 'app_name') or DEFAULT_SETTINGS['app_name']
                branch_name = _str(form, 'branch_name') or DEFAULT_SETTINGS['branch_name']
                project_id = upsert_project(project_key, project_name, app_name, branch_name)
                next_iter = get_next_iteration(project_id)
                iteration_no = clamp_int(_str(form, 'iteration_number'), next_iter, 1)

                letter = {
                    'project_id': project_id,
                    'iteration_no': iteration_no,
                    'tele_number': _str(form, 'tele_number') or DEFAULT_SETTINGS['tele_number'],
                    'branch_name': branch_name,
                    'apartment': _str(form, 'apartment') or DEFAULT_SETTINGS['apartment'],
                    'building': _str(form, 'building') or DEFAULT_SETTINGS['building'],
                    'city': _str(form, 'city') or DEFAULT_SETTINGS['city'],
                    'pin': _str(form, 'pin') or DEFAULT_SETTINGS['pin'],
                    'letter_number': _str(form, 'letter_number') or DEFAULT_SETTINGS['letter_number'],
                    'letter_date': _str(form, 'letter_date') or today_text(),
                    'app_name': app_name,
                    'responsible_person': _str(form, 'responsible_person') or DEFAULT_SETTINGS['responsible_person'],
                    'designation': _str(form, 'designation') or DEFAULT_SETTINGS['designation'],
                    'appointment': _str(form, 'appointment') or DEFAULT_SETTINGS['appointment'],
                }

                receivers = _list(form, 'receiver_branches') or ['Receiver Branch 1']
                copytos = _list(form, 'copy_to_branches') or ['Branch 1']
                references = _list(form, 'reference_letters') or []
                body_paragraphs = _list(form, 'body_paragraphs') or ['']
                chronology_rows = []
                for d, a in zip(_list(form, 'chronology_date'), _list(form, 'chronology_activity')):
                    chronology_rows.append({'event_date': d, 'activity': a})

                # ── Upsert letter (handles re-generation) ──
                letter_id, is_new = upsert_letter(letter)
                save_letter_relations(letter_id, receivers, copytos, body_paragraphs, references, chronology_rows)
                save_letter_styles(letter_id,
                                   {'font_family': 'Arial', 'font_size': 12},
                                   {}, {'mode': 'auto', 'width': 6.5, 'height': 3.5})

                # Build observation payload
                order_ids = safe_json_loads(_str(form, 'selected_obs_order'), [])
                selected_payload: list[dict] = []
                appendix_count = 0
                chronology_present = len(chronology_rows) > 0
                for obs_id in order_ids:
                    if not str(obs_id).isdigit():
                        continue
                    key = str(obs_id)
                    if _str(form, f'obs_use_{key}') not in {'1', 'on', 'true', 'yes'}:
                        continue
                    row = get_observation(int(key))
                    if not row:
                        continue
                    include_app = _str(form, f'obs_appendix_{key}') in {'1', 'on', 'true', 'yes'}
                    status = _str(form, f'obs_status_{key}') or 'open'
                    appendix_label = ''
                    if include_app:
                        offset = appendix_count + (1 if chronology_present else 0)
                        letter_code = appendices_label(offset)  # e.g. "A", "B", "J"
                        appendix_label = f'Appendix {letter_code}'
                        appendix_count += 1
                    selected_payload.append({
                        'observation_id': int(key),
                        'order_index': len(selected_payload) + 1,
                        'title': row['title'],
                        'description': row['description'],
                        'status': status,
                        'include_appendix': include_app,
                        'appendix_label': appendix_label,
                        'remarks': '',
                        'image_field': f'obs_images_{key}',
                    })

                if not selected_payload:
                    raise ValueError('Select at least one observation.')

                letter_obs_ids = save_letter_observations(letter_id, selected_payload)

                # Save images
                image_defaults = {'mode': 'auto', 'width': 6.5, 'height': 3.5}
                for payload, letter_obs_id in zip(selected_payload, letter_obs_ids):
                    files = _files(form, payload['image_field'])
                    records = []
                    if files:
                        for idx, f in enumerate(files, 1):
                            raw = f.file.read()
                            if not raw:
                                continue
                            ext = Path(safe_filename(f.filename)).suffix.lower()
                            if ext not in {'.png', '.jpg', '.jpeg', '.webp'}:
                                continue
                            dest_dir = UPLOADS_DIR / project_key / f'letter_{letter_id}' / f'obs_{payload["observation_id"]}'
                            dest_dir.mkdir(parents=True, exist_ok=True)
                            dest = dest_dir / f'{idx}_{uuid.uuid4().hex}.png'
                            meta = sanitize_and_save_image(raw, dest, max_width=1600)
                            records.append({
                                'file_path': str(dest), 'original_name': safe_filename(f.filename),
                                'mime_type': 'image/png', 'file_size': len(raw),
                                'width': meta['width'], 'height': meta['height'],
                                'width_px': meta['width'], 'height_px': meta['height'],
                                'mode': _str(form, f'obs_img_mode_{payload["observation_id"]}') or 'auto',
                                'manual_width': clamp_float(_str(form, f'obs_img_width_{payload["observation_id"]}'), 6.5, 1, 12),
                                'manual_height': clamp_float(_str(form, f'obs_img_height_{payload["observation_id"]}'), 3.5, 1, 12),
                            })
                    else:
                        # Fall back to library images
                        for lib_img in get_observation_images(payload['observation_id']):
                            records.append(dict(lib_img))
                    save_letter_images(letter_obs_id, records)
                    payload['images'] = records

                # Build history AFTER saving
                history = get_project_history_matrix(project_id)

                # Generate DOCX in memory and send as download
                tmp_path = Path('/tmp') / f'vlt_{uuid.uuid4().hex}.docx'
                rel_data = get_letter_relations(letter_id)
                rel_data['body_paragraphs'] = list(rel_data['body_paragraphs'])
                rel_data['reference_letters'] = list(rel_data['reference_letters'])
                rel_data['recipients'] = list(rel_data['recipients'])
                rel_data['copytos'] = list(rel_data['copytos'])
                rel_data['chronology'] = list(rel_data['chronology'])

                intro_text = (
                    'Points observed during vetting of the application including recommendation '
                    'are given in succeeding paras and a presentation of the same has been shared '
                    'with application sponsor for early rectification.'
                )
                letter['intro_paragraph'] = intro_text
                letter['project_name'] = project_name

                generate_docx_from_letter(
                    TEMPLATE_PATH, tmp_path, letter, rel_data,
                    selected_payload, history,
                    {'global': {'font_family': 'Arial', 'font_size': 12}, 'components': {}}
                )

                docx_bytes = tmp_path.read_bytes()
                tmp_path.unlink(missing_ok=True)

                fname = f'{slugify(project_name)}_iter_{iteration_no}.docx'
                # Store filename in session-like param and redirect
                # But we need to deliver bytes — use a temp token in /tmp
                token = uuid.uuid4().hex
                token_path = Path('/tmp') / f'vlt_dl_{token}.docx'
                token_path.write_bytes(docx_bytes)
                fname_enc = quote(fname)
                self.redirect(
                    f'/download/{token}?filename={fname_enc}&project={quote(project_name)}'
                    f'&msg={quote("DOCX generated — downloading now.")}'
                )
                return

        except Exception as exc:
            import traceback
            log(f'ERROR: {exc}\n{traceback.format_exc()}')
            proj = ''
            try:
                proj = _str(form, 'project_name') or ''  # noqa
            except Exception:
                pass
            suffix = f'&project={quote(proj)}' if proj else ''
            self.redirect(f'/?err={quote(str(exc))}{suffix}')
            return

        self.send_error(404)

    def do_GET(self):  # noqa: F811 (override to add /download/)
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == '/':
            msg = unquote(qs.get('msg', [''])[0])
            err = unquote(qs.get('err', [''])[0])
            project = qs.get('project', [''])[0] or None
            ctx = build_context(msg, err, project)
            self.send_html(ctx['html'])
            return

        if path.startswith('/download/'):
            token = path.split('/download/', 1)[1]
            if not token.replace('-', '').replace('_', '').isalnum():
                self.send_error(400)
                return
            token_path = Path('/tmp') / f'vlt_dl_{token}.docx'
            filename = unquote(qs.get('filename', ['document.docx'])[0])
            msg = unquote(qs.get('msg', [''])[0])
            project = qs.get('project', [''])[0] or None
            if not token_path.exists():
                # If already downloaded, redirect home with message
                self.redirect(f'/?msg={quote("Already downloaded.")}&project={quote(project or "")}')
                return
            data = token_path.read_bytes()
            token_path.unlink(missing_ok=True)
            self.send_bytes(
                data,
                'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                filename,
            )
            return

        if path.startswith('/static/'):
            fname = unquote(path.split('/static/', 1)[1])
            fpath = (STATIC_DIR / fname).resolve()
            if not fpath.exists() or not str(fpath).startswith(str(STATIC_DIR.resolve())):
                self.send_error(404)
                return
            ct = {'css': 'text/css', 'js': 'application/javascript'}.get(
                fpath.suffix.lstrip('.'), 'application/octet-stream')
            self.send_file(fpath, ct)
            return

        if path.startswith('/uploads/'):
            fname = unquote(path.split('/uploads/', 1)[1])
            fpath = (UPLOADS_DIR / fname).resolve()
            if not fpath.exists() or not str(fpath).startswith(str(UPLOADS_DIR.resolve())):
                self.send_error(404)
                return
            self.send_file(fpath, 'image/png')
            return

        self.send_error(404)


def main() -> None:
    init_db()
    if not TEMPLATE_PATH.exists():
        print(f'Missing template: {TEMPLATE_PATH}', file=sys.stderr)
        sys.exit(1)
    host = '127.0.0.1'
    port = 8000
    server = ThreadingHTTPServer((host, port), Handler)
    print(f'Vetting Letter Tool running at http://{host}:{port}')
    print('Press Ctrl+C to stop.')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nStopped.')


if __name__ == '__main__':
    main()
