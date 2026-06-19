from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from utils import now_iso, safe_json_dumps, safe_json_loads

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / 'data'
DB_PATH = DATA_DIR / 'app.db'

DEFAULT_SETTINGS = {
    'project_name': 'WebApp Testing Project',
    'iteration_number': '',
    'tele_number': '000000',
    'branch_name': 'Name of Branch',
    'apartment': 'Appartment',
    'building': 'Building',
    'city': 'City',
    'pin': 'pin number',
    'letter_number': 'Letter number',
    'letter_date': '',
    'app_name': 'APP NAME',
    'responsible_person': 'Name of the responsible person',
    'designation': 'Designation',
    'appointment': 'Appointment',
    'body_style': json.dumps({'font_family': 'Arial', 'font_size': 12}, ensure_ascii=False),
    'global_style': json.dumps({'font_family': 'Arial', 'font_size': 12}, ensure_ascii=False),
    'image_default_mode': 'auto',
    'image_default_width': '6.5',
    'image_default_height': '3.5',
}

DEFAULT_OBSERVATIONS = [
    ('Watermarking Not Implemented', 'Any document to be downloaded from website should have watermark in it. The watermark should include IP Address of User and Date & Time in it.'),
    ('Broken Links', 'Multiple broken links are observed throughout the application. Multiple inactive links are observed in Dashboard and can be observed in browser console.'),
    ('Popup not implemented', 'Popup windows are not implemented where required. Important alerts should be displayed to the user.'),
    ('Data Validation not implemented', 'Input validation is not implemented for important fields. Invalid data should be rejected with proper messages.'),
    ('Inactive Link/ Link not visible', 'Some links are inactive or not visible to the user, which affects navigation and usability.'),
    ('Download File', 'Download functionality is not working as expected or the downloaded file is not available to the user.'),
    ('Error on Link', 'Clicking the link produces an error or an unexpected response instead of the intended page.'),
    ('Active Internet Links', 'External or active internet links are present in the application and should be reviewed according to policy.'),
    ('Non-responsive Links', 'Some links do not respond when clicked and do not navigate to the intended destination.'),
]


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    conn.execute('PRAGMA journal_mode = WAL')
    conn.execute('PRAGMA synchronous = FULL')
    return conn


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        conn.executescript(
            '''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT '',
                active INTEGER NOT NULL DEFAULT 1,
                sort_order INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_key TEXT NOT NULL UNIQUE,
                project_name TEXT NOT NULL,
                app_name TEXT NOT NULL DEFAULT '',
                branch_name TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS letters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                iteration_no INTEGER NOT NULL,
                letter_number TEXT NOT NULL,
                letter_date TEXT NOT NULL,
                tele_number TEXT NOT NULL,
                branch_name TEXT NOT NULL,
                apartment TEXT NOT NULL,
                building TEXT NOT NULL,
                city TEXT NOT NULL,
                pin TEXT NOT NULL,
                app_name TEXT NOT NULL,
                responsible_person TEXT NOT NULL,
                designation TEXT NOT NULL,
                appointment TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
            );

            CREATE UNIQUE INDEX IF NOT EXISTS uq_letters_project_iter
                ON letters(project_id, iteration_no);

            CREATE TABLE IF NOT EXISTS letter_recipients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                letter_id INTEGER NOT NULL,
                order_index INTEGER NOT NULL,
                branch_name TEXT NOT NULL,
                FOREIGN KEY(letter_id) REFERENCES letters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS letter_copytos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                letter_id INTEGER NOT NULL,
                order_index INTEGER NOT NULL,
                branch_name TEXT NOT NULL,
                FOREIGN KEY(letter_id) REFERENCES letters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS letter_body_paragraphs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                letter_id INTEGER NOT NULL,
                order_index INTEGER NOT NULL,
                body_text TEXT NOT NULL,
                FOREIGN KEY(letter_id) REFERENCES letters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS letter_reference_letters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                letter_id INTEGER NOT NULL,
                order_index INTEGER NOT NULL,
                ref_text TEXT NOT NULL,
                FOREIGN KEY(letter_id) REFERENCES letters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS letter_chronology (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                letter_id INTEGER NOT NULL,
                order_index INTEGER NOT NULL,
                event_date TEXT NOT NULL,
                activity TEXT NOT NULL,
                FOREIGN KEY(letter_id) REFERENCES letters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS letter_styles (
                letter_id INTEGER PRIMARY KEY,
                global_style_json TEXT NOT NULL,
                component_style_json TEXT NOT NULL,
                image_defaults_json TEXT NOT NULL,
                FOREIGN KEY(letter_id) REFERENCES letters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS letter_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                letter_id INTEGER NOT NULL,
                observation_id INTEGER NOT NULL,
                order_index INTEGER NOT NULL,
                status TEXT NOT NULL,
                include_appendix INTEGER NOT NULL DEFAULT 1,
                appendix_label TEXT NOT NULL DEFAULT '',
                remarks TEXT NOT NULL DEFAULT '',
                FOREIGN KEY(letter_id) REFERENCES letters(id) ON DELETE CASCADE,
                FOREIGN KEY(observation_id) REFERENCES observations(id) ON DELETE RESTRICT
            );

            CREATE TABLE IF NOT EXISTS letter_observation_images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                letter_observation_id INTEGER NOT NULL,
                order_index INTEGER NOT NULL,
                file_path TEXT NOT NULL,
                original_name TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                width INTEGER NOT NULL,
                height INTEGER NOT NULL,
                mode TEXT NOT NULL,
                manual_width REAL,
                manual_height REAL,
                FOREIGN KEY(letter_observation_id) REFERENCES letter_observations(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS observation_assets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                observation_id INTEGER NOT NULL,
                order_index INTEGER NOT NULL,
                file_path TEXT NOT NULL,
                original_name TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                width INTEGER NOT NULL,
                height INTEGER NOT NULL,
                mode TEXT NOT NULL,
                manual_width REAL,
                manual_height REAL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(observation_id) REFERENCES observations(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_letters_project_id ON letters(project_id);
            CREATE INDEX IF NOT EXISTS idx_letter_obs_letter_id ON letter_observations(letter_id);
            CREATE INDEX IF NOT EXISTS idx_letter_obs_obs_id ON letter_observations(observation_id);
            CREATE INDEX IF NOT EXISTS idx_letter_imgs_obs_id ON letter_observation_images(letter_observation_id);
            '''
        )
        # Try to add the unique index on letters if it doesn't exist yet (migration)
        try:
            conn.execute(
                'CREATE UNIQUE INDEX IF NOT EXISTS uq_letters_project_iter ON letters(project_id, iteration_no)'
            )
        except Exception:
            pass
        # Seed settings if absent
        for key, value in DEFAULT_SETTINGS.items():
            row = conn.execute('SELECT 1 FROM settings WHERE key=?', (key,)).fetchone()
            if not row:
                conn.execute('INSERT INTO settings(key, value) VALUES(?, ?)', (key, value))
        # Unique index on observation titles
        try:
            conn.execute(
                'CREATE UNIQUE INDEX IF NOT EXISTS idx_observations_title_nocase ON observations(title COLLATE NOCASE)'
            )
        except Exception:
            pass
        # Seed observations if absent
        count = conn.execute('SELECT COUNT(*) AS c FROM observations').fetchone()['c']
        if count == 0:
            t = now_iso()
            for i, (title, description) in enumerate(DEFAULT_OBSERVATIONS, start=1):
                conn.execute(
                    '''INSERT INTO observations(title, description, category, active, sort_order, created_at, updated_at)
                       VALUES(?,?,?,?,?,?,?)''',
                    (title, description, 'General', 1, i, t, t),
                )


def get_settings() -> dict[str, Any]:
    out = dict(DEFAULT_SETTINGS)
    with connect() as conn:
        for row in conn.execute('SELECT key, value FROM settings'):
            out[row['key']] = row['value']
    return out


def set_settings(values: dict[str, Any]) -> None:
    with connect() as conn:
        for key, value in values.items():
            conn.execute(
                'INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                (key, '' if value is None else str(value)),
            )


def save_settings(values: dict[str, Any]) -> None:
    set_settings(values)


def list_observations() -> list[sqlite3.Row]:
    with connect() as conn:
        return list(conn.execute('SELECT * FROM observations ORDER BY sort_order ASC, id ASC'))


def get_observation(obs_id: int):
    with connect() as conn:
        return conn.execute('SELECT * FROM observations WHERE id=?', (obs_id,)).fetchone()


def upsert_observation(obs_id: int | None, title: str, description: str, category: str, active: bool, sort_order: int) -> int:
    t = now_iso()
    with connect() as conn:
        exists = conn.execute(
            'SELECT id FROM observations WHERE title = ? COLLATE NOCASE AND (? IS NULL OR id <> ?)',
            (title, obs_id, obs_id)
        ).fetchone()
        if exists:
            raise ValueError('Observation title already exists.')
        if obs_id:
            conn.execute(
                '''UPDATE observations
                   SET title=?, description=?, category=?, active=?, sort_order=?, updated_at=?
                   WHERE id=?''',
                (title, description, category, 1 if active else 0, sort_order, t, obs_id),
            )
            return obs_id
        cur = conn.execute(
            '''INSERT INTO observations(title, description, category, active, sort_order, created_at, updated_at)
               VALUES(?,?,?,?,?,?,?)''',
            (title, description, category, 1 if active else 0, sort_order, t, t),
        )
        return int(cur.lastrowid)


def delete_observation(obs_id: int) -> None:
    delete_observation_assets(obs_id)
    with connect() as conn:
        conn.execute('DELETE FROM observations WHERE id=?', (obs_id,))


def list_projects() -> list[sqlite3.Row]:
    with connect() as conn:
        return list(conn.execute('SELECT * FROM projects ORDER BY updated_at DESC, id DESC'))


def get_project_by_key(project_key: str):
    with connect() as conn:
        return conn.execute('SELECT * FROM projects WHERE project_key=?', (project_key,)).fetchone()


def get_project_by_id(project_id: int):
    with connect() as conn:
        return conn.execute('SELECT * FROM projects WHERE id=?', (project_id,)).fetchone()


def upsert_project(project_key: str, project_name: str, app_name: str, branch_name: str) -> int:
    t = now_iso()
    with connect() as conn:
        row = conn.execute('SELECT id FROM projects WHERE project_key=?', (project_key,)).fetchone()
        if row:
            conn.execute(
                '''UPDATE projects SET project_name=?, app_name=?, branch_name=?, updated_at=? WHERE project_key=?''',
                (project_name, app_name, branch_name, t, project_key),
            )
            return int(row['id'])
        cur = conn.execute(
            '''INSERT INTO projects(project_key, project_name, app_name, branch_name, created_at, updated_at)
               VALUES(?,?,?,?,?,?)''',
            (project_key, project_name, app_name, branch_name, t, t),
        )
        return int(cur.lastrowid)


def update_project(project_id: int, project_name: str, app_name: str, branch_name: str) -> None:
    t = now_iso()
    with connect() as conn:
        conn.execute(
            '''UPDATE projects SET project_name=?, app_name=?, branch_name=?, updated_at=? WHERE id=?''',
            (project_name, app_name, branch_name, t, project_id),
        )


def delete_project(project_id: int) -> None:
    """Delete project and all its letters (cascade)."""
    with connect() as conn:
        conn.execute('DELETE FROM projects WHERE id=?', (project_id,))


def get_next_iteration(project_id: int) -> int:
    with connect() as conn:
        row = conn.execute(
            'SELECT COALESCE(MAX(iteration_no), 0) AS m FROM letters WHERE project_id=?',
            (project_id,)
        ).fetchone()
        return int(row['m']) + 1


def upsert_letter(letter: dict) -> tuple[int, bool]:
    """
    Insert or update a letter for a given project+iteration.
    Returns (letter_id, is_new).
    If iteration already exists, update it and clear all relations so they can be re-saved.
    """
    t = now_iso()
    with connect() as conn:
        existing = conn.execute(
            'SELECT id FROM letters WHERE project_id=? AND iteration_no=?',
            (letter['project_id'], letter['iteration_no'])
        ).fetchone()
        if existing:
            letter_id = int(existing['id'])
            conn.execute(
                '''UPDATE letters SET
                    letter_number=?, letter_date=?, tele_number=?,
                    branch_name=?, apartment=?, building=?, city=?, pin=?,
                    app_name=?, responsible_person=?, designation=?, appointment=?,
                    updated_at=?
                   WHERE id=?''',
                (
                    letter['letter_number'], letter['letter_date'], letter['tele_number'],
                    letter['branch_name'], letter['apartment'], letter['building'],
                    letter['city'], letter['pin'], letter['app_name'],
                    letter['responsible_person'], letter['designation'], letter['appointment'],
                    t, letter_id,
                )
            )
            # Clear existing relations so they are re-inserted fresh
            for tbl in ('letter_recipients', 'letter_copytos', 'letter_body_paragraphs',
                        'letter_reference_letters', 'letter_chronology',
                        'letter_styles', 'letter_observations'):
                conn.execute(f'DELETE FROM {tbl} WHERE letter_id=?', (letter_id,))
            return letter_id, False
        cur = conn.execute(
            '''INSERT INTO letters(
                   project_id, iteration_no, letter_number, letter_date, tele_number,
                   branch_name, apartment, building, city, pin, app_name,
                   responsible_person, designation, appointment, created_at, updated_at
               ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (
                letter['project_id'], letter['iteration_no'], letter['letter_number'], letter['letter_date'],
                letter['tele_number'], letter['branch_name'], letter['apartment'], letter['building'],
                letter['city'], letter['pin'], letter['app_name'], letter['responsible_person'],
                letter['designation'], letter['appointment'], t, t,
            ),
        )
        return int(cur.lastrowid), True


def insert_letter(letter: dict) -> int:
    """Legacy insert — use upsert_letter for new code."""
    lid, _ = upsert_letter(letter)
    return lid


def save_letter_relations(letter_id: int, recipients: list[str], copytos: list[str], body_paragraphs: list[str], reference_letters: list[str], chronology: list[dict[str, str]]) -> None:
    with connect() as conn:
        conn.execute('DELETE FROM letter_recipients WHERE letter_id=?', (letter_id,))
        conn.execute('DELETE FROM letter_copytos WHERE letter_id=?', (letter_id,))
        conn.execute('DELETE FROM letter_body_paragraphs WHERE letter_id=?', (letter_id,))
        conn.execute('DELETE FROM letter_reference_letters WHERE letter_id=?', (letter_id,))
        conn.execute('DELETE FROM letter_chronology WHERE letter_id=?', (letter_id,))
        for idx, branch in enumerate(recipients, start=1):
            conn.execute('INSERT INTO letter_recipients(letter_id, order_index, branch_name) VALUES(?,?,?)', (letter_id, idx, branch))
        for idx, branch in enumerate(copytos, start=1):
            conn.execute('INSERT INTO letter_copytos(letter_id, order_index, branch_name) VALUES(?,?,?)', (letter_id, idx, branch))
        for idx, text in enumerate(body_paragraphs, start=1):
            conn.execute('INSERT INTO letter_body_paragraphs(letter_id, order_index, body_text) VALUES(?,?,?)', (letter_id, idx, text))
        for idx, text in enumerate(reference_letters, start=1):
            conn.execute('INSERT INTO letter_reference_letters(letter_id, order_index, ref_text) VALUES(?,?,?)', (letter_id, idx, text))
        for idx, item in enumerate(chronology, start=1):
            conn.execute('INSERT INTO letter_chronology(letter_id, order_index, event_date, activity) VALUES(?,?,?,?)', (letter_id, idx, item['event_date'], item['activity']))


def save_letter_styles(letter_id: int, global_style: dict[str, Any], component_styles: dict[str, Any], image_defaults: dict[str, Any]) -> None:
    with connect() as conn:
        conn.execute(
            '''INSERT INTO letter_styles(letter_id, global_style_json, component_style_json, image_defaults_json)
               VALUES(?,?,?,?)
               ON CONFLICT(letter_id) DO UPDATE SET global_style_json=excluded.global_style_json,
                                                 component_style_json=excluded.component_style_json,
                                                 image_defaults_json=excluded.image_defaults_json''',
            (letter_id, safe_json_dumps(global_style), safe_json_dumps(component_styles), safe_json_dumps(image_defaults)),
        )


def save_letter_observations(letter_id: int, observations: list[dict[str, Any]]) -> list[int]:
    ids: list[int] = []
    with connect() as conn:
        conn.execute('DELETE FROM letter_observations WHERE letter_id=?', (letter_id,))
        for obs in observations:
            cur = conn.execute(
                '''INSERT INTO letter_observations(letter_id, observation_id, order_index, status, include_appendix, appendix_label, remarks)
                   VALUES(?,?,?,?,?,?,?)''',
                (
                    letter_id,
                    obs['observation_id'],
                    obs['order_index'],
                    obs['status'],
                    1 if obs.get('include_appendix', True) else 0,
                    obs.get('appendix_label', ''),
                    obs.get('remarks', ''),
                ),
            )
            ids.append(int(cur.lastrowid))
    return ids


def save_letter_images(letter_observation_id: int, images: list[dict[str, Any]]) -> None:
    with connect() as conn:
        conn.execute('DELETE FROM letter_observation_images WHERE letter_observation_id=?', (letter_observation_id,))
        for idx, img in enumerate(images, start=1):
            conn.execute(
                '''INSERT INTO letter_observation_images(
                       letter_observation_id, order_index, file_path, original_name, mime_type,
                       file_size, width, height, mode, manual_width, manual_height
                   ) VALUES(?,?,?,?,?,?,?,?,?,?,?)''',
                (
                    letter_observation_id, idx, img['file_path'], img['original_name'], img['mime_type'],
                    img['file_size'], img['width'], img['height'], img['mode'], img.get('manual_width'), img.get('manual_height')
                ),
            )


def replace_observation_images(observation_id: int, images: list[dict[str, Any]]) -> None:
    with connect() as conn:
        old_rows = conn.execute('SELECT file_path FROM observation_assets WHERE observation_id=?', (observation_id,)).fetchall()
        conn.execute('DELETE FROM observation_assets WHERE observation_id=?', (observation_id,))
        for idx, img in enumerate(images, start=1):
            conn.execute(
                '''INSERT INTO observation_assets(
                       observation_id, order_index, file_path, original_name, mime_type,
                       file_size, width, height, mode, manual_width, manual_height, created_at
                   ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)''',
                (
                    observation_id, idx, img['file_path'], img['original_name'], img['mime_type'],
                    img['file_size'], img['width'], img['height'], img['mode'], img.get('manual_width'), img.get('manual_height'), now_iso()
                ),
            )
    for row in old_rows:
        try:
            Path(row['file_path']).unlink(missing_ok=True)
        except Exception:
            pass


def get_observation_images(observation_id: int) -> list[sqlite3.Row]:
    with connect() as conn:
        return list(conn.execute('SELECT * FROM observation_assets WHERE observation_id=? ORDER BY order_index ASC, id ASC', (observation_id,)))


def delete_observation_assets(observation_id: int) -> None:
    with connect() as conn:
        rows = conn.execute('SELECT file_path FROM observation_assets WHERE observation_id=?', (observation_id,)).fetchall()
        conn.execute('DELETE FROM observation_assets WHERE observation_id=?', (observation_id,))
    for row in rows:
        try:
            Path(row['file_path']).unlink(missing_ok=True)
        except Exception:
            pass


def get_letter(letter_id: int):
    with connect() as conn:
        return conn.execute('SELECT * FROM letters WHERE id=?', (letter_id,)).fetchone()


def get_project_letters(project_id: int) -> list[sqlite3.Row]:
    with connect() as conn:
        # Deduplicate by iteration_no — get the latest letter_id per iteration
        return list(conn.execute(
            '''SELECT * FROM letters WHERE project_id=?
               AND id IN (
                   SELECT MAX(id) FROM letters WHERE project_id=? GROUP BY iteration_no
               )
               ORDER BY iteration_no ASC''',
            (project_id, project_id)
        ))


def get_letter_relations(letter_id: int) -> dict[str, list[sqlite3.Row]]:
    with connect() as conn:
        return {
            'recipients': list(conn.execute('SELECT * FROM letter_recipients WHERE letter_id=? ORDER BY order_index ASC', (letter_id,))),
            'copytos': list(conn.execute('SELECT * FROM letter_copytos WHERE letter_id=? ORDER BY order_index ASC', (letter_id,))),
            'body_paragraphs': list(conn.execute('SELECT * FROM letter_body_paragraphs WHERE letter_id=? ORDER BY order_index ASC', (letter_id,))),
            'reference_letters': list(conn.execute('SELECT * FROM letter_reference_letters WHERE letter_id=? ORDER BY order_index ASC', (letter_id,))),
            'chronology': list(conn.execute('SELECT * FROM letter_chronology WHERE letter_id=? ORDER BY order_index ASC', (letter_id,))),
            'styles': conn.execute('SELECT * FROM letter_styles WHERE letter_id=?', (letter_id,)).fetchone(),
        }


def get_letter_observations(letter_id: int) -> list[sqlite3.Row]:
    with connect() as conn:
        return list(conn.execute(
            'SELECT lo.*, o.title, o.description FROM letter_observations lo JOIN observations o ON o.id = lo.observation_id WHERE lo.letter_id=? ORDER BY lo.order_index ASC',
            (letter_id,)
        ))


def get_letter_observation_images(letter_observation_id: int) -> list[sqlite3.Row]:
    with connect() as conn:
        return list(conn.execute(
            'SELECT * FROM letter_observation_images WHERE letter_observation_id=? ORDER BY order_index ASC',
            (letter_observation_id,)
        ))


def get_project_history_matrix(project_id: int) -> dict[str, Any]:
    """
    Build history matrix — one column per unique iteration_no.
    Handles re-generated iterations by using latest letter per iteration.
    """
    letters = get_project_letters(project_id)  # already deduplicated by iteration_no
    if not letters:
        return {'letters': [], 'rows': []}

    letter_maps: list[dict[int, str]] = []
    for letter in letters:
        with connect() as conn:
            rows = conn.execute(
                'SELECT observation_id, status FROM letter_observations WHERE letter_id=?',
                (letter['id'],)
            ).fetchall()
        letter_maps.append({int(r['observation_id']): str(r['status']) for r in rows})

    with connect() as conn:
        obs_rows = conn.execute(
            '''SELECT DISTINCT o.*
               FROM letter_observations lo
               JOIN observations o ON o.id = lo.observation_id
               JOIN letters l ON l.id = lo.letter_id
               WHERE l.project_id=?
                 AND l.id IN (
                     SELECT MAX(id) FROM letters WHERE project_id=? GROUP BY iteration_no
                 )
               ORDER BY o.sort_order ASC, o.id ASC''',
            (project_id, project_id),
        ).fetchall()

    rows = []
    for obs in obs_rows:
        obs_dict = dict(obs)
        cells = []
        for lmap in letter_maps:
            if int(obs_dict['id']) not in lmap:
                cells.append('-')
            else:
                cells.append('✔' if lmap[int(obs_dict['id'])].lower() == 'mitigated' else '✘')
        rows.append({'observation': obs_dict, 'cells': cells})
    return {'letters': [dict(l) for l in letters], 'rows': rows}


def get_mitigated_obs_ids_for_project(project_id: int) -> set[int]:
    """
    Return set of observation IDs that were EVER marked mitigated in any
    earlier iteration of this project. Used to lock UI for those points.
    """
    with connect() as conn:
        rows = conn.execute(
            '''SELECT DISTINCT lo.observation_id
               FROM letter_observations lo
               JOIN letters l ON l.id = lo.letter_id
               WHERE l.project_id=? AND lo.status='mitigated' ''',
            (project_id,)
        ).fetchall()
    return {int(r['observation_id']) for r in rows}


def get_default_style_bundle() -> dict[str, Any]:
    return {
        'global': {
            'font_family': 'Arial',
            'font_size': 12,
            'bold': False,
            'italic': False,
            'underline': False,
            'color': '000000',
            'alignment': 'left',
            'space_before': 0,
            'space_after': 0,
            'line_spacing': 1.0,
            'left_indent': 0,
            'right_indent': 0,
            'first_line_indent': 0,
        },
        'components': {},
    }


def load_bundle_from_settings() -> dict[str, Any]:
    settings = get_settings()
    bundle = get_default_style_bundle()
    bundle['global'] = safe_json_loads(settings.get('global_style'), bundle['global'])
    return bundle
