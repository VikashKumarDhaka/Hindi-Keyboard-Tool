"""
docx_engine.py — Generates a properly formatted vetting letter DOCX.

Key design decisions (derived from template analysis):
  - Page: A4 (8.268 in × 11.693 in), margins L=1.0 R=0.706 T=0.705 B=0.312
  - Usable text width: 6.562 in
  - Font: Arial 12pt throughout body; bold+12pt for titles; 13.5pt for sign/ref
  - All appendices start on a NEW PAGE using page_break_before on their heading
  - Appendix heading: "Appendix X" bold, centered, Arial 12pt
  - Ref line:  "(Ref Para 3 S.No. 3.N of Branch letter No NUM Date DATE)" centered, Arial 13.5pt
  - Body paragraph in appendix: "Title:\tDescription…" using tab separator, Arial 12pt
  - Images: centered, constrained to usable width
  - Observation table: 3 cols (S.No, Observation, Remarks) for Iter-1;
                        extended matrix for Iter-2+
"""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor, Emu
from docx.table import Table
from docx.text.paragraph import Paragraph

from utils import appendices_label, roman_numeral

# ── Exact paragraph indices from template analysis ──
_P = {
    'tele':        0,
    'blank1':      1,
    'branch':      2,
    'apartment':   3,
    'building':    4,
    'city':        5,
    'blank6':      6,
    'letter_no':   7,
    'blank8':      8,
    'receiver1':   9,
    'receiver2':  10,
    'blank11':    11,
    'blank12':    12,
    'app_name':   13,
    'blank14':    14,
    'blank15':    15,
    'ref_header': 16,
    'blank17':    17,
    'ref1':       18,
    'blank19':    19,
    'ref2':       20,
    'blank21':    21,
    'body':       22,
    'blank23':    23,
    'intro':      24,
    'blank25':    25,
    'blank26':    26,
    'blank27':    27,
    'blank28':    28,
    'sign_name':  29,
    'designation':30,
    'appointment':31,
    'for_ceo':    32,
    'blank33':    33,
    'enclosure':  34,
    'blank35':    35,
    'copy_label': 36,
    'blank37':    37,
    'copy1':      38,
    'copy2':      39,
    # Para 40 onward = appendix section (trimmed before our additions)
    'appendix_start': 40,
}

USABLE_WIDTH_IN = 6.562   # inches (derived from template margins)
MAX_IMG_WIDTH_IN = 6.5
MAX_IMG_HEIGHT_IN = 4.0


# ════════════════════════════════════════════
#  Low-level XML helpers
# ════════════════════════════════════════════

def _add_page_break_before(paragraph) -> None:
    """Set page_break_before = true via pPr/pageBreakBefore XML element."""
    pPr = paragraph._p.get_or_add_pPr()
    pb = OxmlElement('w:pageBreakBefore')
    pb.set(qn('w:val'), '1')
    # Remove existing if any
    for existing in pPr.findall(qn('w:pageBreakBefore')):
        pPr.remove(existing)
    pPr.append(pb)


def _set_run_font(run, name: str = 'Arial', size_pt: float = 12,
                  bold: bool = False, italic: bool = False,
                  underline: bool = False, color: str | None = None) -> None:
    f = run.font
    f.name = name
    f.size = Pt(size_pt)
    f.bold = bold
    f.italic = italic
    f.underline = underline
    if color:
        try:
            f.color.rgb = RGBColor.from_string(color.replace('#', '').upper()[:6])
        except Exception:
            pass
    # Ensure rFonts is set (Word sometimes ignores font.name alone)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn('w:ascii'), name)
    rFonts.set(qn('w:hAnsi'), name)
    rFonts.set(qn('w:cs'), name)


def _clear_paragraph(paragraph) -> None:
    """Remove all runs and bookmarks, keep pPr."""
    p = paragraph._p
    for child in list(p):
        tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
        if tag not in ('pPr',):
            p.remove(child)


def _set_para_text(paragraph, text: str, *,
                   bold: bool = False,
                   size_pt: float = 12,
                   align: WD_ALIGN_PARAGRAPH | None = None,
                   font: str = 'Arial') -> None:
    _clear_paragraph(paragraph)
    run = paragraph.add_run(text)
    _set_run_font(run, name=font, size_pt=size_pt, bold=bold)
    if align is not None:
        paragraph.alignment = align


def _para_format(paragraph, *,
                 space_before_pt: float = 0,
                 space_after_pt: float = 0,
                 line_spacing: float | None = None) -> None:
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(space_before_pt)
    fmt.space_after = Pt(space_after_pt)
    if line_spacing is not None:
        fmt.line_spacing = line_spacing


def _new_paragraph_after(anchor) -> Paragraph:
    """Insert a blank paragraph after anchor, inheriting no list style."""
    new_p = OxmlElement('w:p')
    anchor._p.addnext(new_p)
    # Wrap in Paragraph proxy
    return Paragraph(new_p, anchor._parent)


def _clone_paragraph_after(source: Paragraph, anchor: Paragraph) -> Paragraph:
    """Deep-clone source paragraph and insert after anchor."""
    cloned = deepcopy(source._p)
    anchor._p.addnext(cloned)
    return Paragraph(cloned, anchor._parent)


# ════════════════════════════════════════════
#  Table helpers
# ════════════════════════════════════════════

def _set_cell(cell, text: str, *, bold: bool = False,
              center: bool = False, size_pt: float = 12,
              font: str = 'Arial') -> None:
    for p in cell.paragraphs:
        for r in list(p.runs):
            r._element.getparent().remove(r._element)
    p = cell.paragraphs[0]
    run = p.add_run(text)
    _set_run_font(run, name=font, size_pt=size_pt, bold=bold)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def _delete_row(row) -> None:
    tr = row._tr
    tr.getparent().remove(tr)


def _clone_last_row(table: Table) -> None:
    last_tr = table.rows[-1]._tr
    last_tr.addnext(deepcopy(last_tr))


# ════════════════════════════════════════════
#  Image sizing
# ════════════════════════════════════════════

def _fit_image(width_px: int, height_px: int,
               mode: str, manual_w: float | None, manual_h: float | None
               ) -> tuple[float, float]:
    """Return (width_in, height_in) for the image."""
    if mode == 'manual' and manual_w and manual_h:
        return float(manual_w), float(manual_h)
    if mode == 'manual' and manual_w:
        ratio = (height_px / width_px) if width_px else 0.6
        return float(manual_w), min(float(manual_w) * ratio, MAX_IMG_HEIGHT_IN)
    if mode == 'manual' and manual_h:
        ratio = (width_px / height_px) if height_px else 1.5
        return min(float(manual_h) * ratio, MAX_IMG_WIDTH_IN), float(manual_h)
    # Auto
    if not width_px or not height_px:
        return MAX_IMG_WIDTH_IN, MAX_IMG_HEIGHT_IN * 0.6
    ratio = width_px / height_px
    w = MAX_IMG_WIDTH_IN
    h = w / ratio
    if h > MAX_IMG_HEIGHT_IN:
        h = MAX_IMG_HEIGHT_IN
        w = h * ratio
    if w > MAX_IMG_WIDTH_IN:
        w = MAX_IMG_WIDTH_IN
        h = w / ratio
    return w, h


# ════════════════════════════════════════════
#  Header / footer helpers
# ════════════════════════════════════════════

def _set_header_footer(doc: Document, iteration_no: int) -> None:
    """
    Template has different_first_page_header_footer = True.
    First page header: line0=RESTRICTED, line2=ITERATION - <roman>
    Other pages header: RESTRICTED centered
    First page footer: RESTRICTED
    """
    sec = doc.sections[0]
    iter_roman = roman_numeral(iteration_no)

    # Regular header (all pages except first)
    hdr = sec.header
    if hdr.paragraphs:
        p = hdr.paragraphs[0]
        _set_para_text(p, 'RESTRICTED', bold=True, size_pt=12,
                       align=WD_ALIGN_PARAGRAPH.CENTER)

    # First page header
    fhdr = sec.first_page_header
    paras = fhdr.paragraphs
    if len(paras) >= 1:
        _set_para_text(paras[0], 'RESTRICTED', bold=True, size_pt=12,
                       align=WD_ALIGN_PARAGRAPH.CENTER)
    if len(paras) >= 3:
        _set_para_text(paras[2], f'ITERATION - {iter_roman}', bold=True, size_pt=12,
                       align=WD_ALIGN_PARAGRAPH.CENTER)

    # First page footer
    fftr = sec.first_page_footer
    fparas = fftr.paragraphs
    if len(fparas) >= 3:
        _set_para_text(fparas[2], 'RESTRICTED', bold=True, size_pt=12,
                       align=WD_ALIGN_PARAGRAPH.CENTER)


# ════════════════════════════════════════════
#  Appendix building
# ════════════════════════════════════════════

def _build_appendix_heading(doc: Document, label: str, continued: bool = False) -> Paragraph:
    """
    Add an appendix heading paragraph at the END of doc body.
    Has page_break_before so it always starts on a new page.
    """
    heading_text = f'Appendix {label}' + (' - Continued' if continued else '')
    p = doc.add_paragraph()
    _clear_paragraph(p)
    run = p.add_run(heading_text)
    _set_run_font(run, name='Arial', size_pt=12, bold=True)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _para_format(p, space_before_pt=0, space_after_pt=0)
    _add_page_break_before(p)
    return p


def _build_appendix_ref_line(doc: Document, branch: str, letter_no: str,
                              letter_date: str, serial_no: int,
                              is_chronology: bool = False) -> Paragraph:
    if is_chronology:
        text = f'(Ref Para 3 of {branch} letter No {letter_no} Date {letter_date})'
    else:
        text = f'(Ref Para 3 S.No. 3.{serial_no} of {branch} letter No {letter_no} Date {letter_date})'
    p = doc.add_paragraph()
    _clear_paragraph(p)
    run = p.add_run(text)
    _set_run_font(run, name='Arial', size_pt=13.5)  # 13.5 pt = 171450 emu (from template)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _para_format(p, space_before_pt=0, space_after_pt=0)
    return p


def _build_appendix_body_line(doc: Document, title: str, description: str) -> Paragraph:
    """
    Creates: "Title:\t<description>" with Title bold.
    Matches template para 43 structure exactly.
    """
    p = doc.add_paragraph()
    _clear_paragraph(p)
    # Set tab stop matching template (List Paragraph style with indent=0)
    r1 = p.add_run(title + ':')
    _set_run_font(r1, name='Arial', size_pt=12, bold=True)
    r2 = p.add_run('\t' + description)
    _set_run_font(r2, name='Arial', size_pt=12, bold=False)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    _para_format(p, space_before_pt=0, space_after_pt=0)
    # Apply List Paragraph style to match template
    try:
        p.style = doc.styles['List Paragraph']
    except Exception:
        pass
    # Force indent to 0 (override list indent)
    fmt = p.paragraph_format
    fmt.left_indent = Inches(0)
    fmt.first_line_indent = Pt(0)
    return p


def _build_image_paragraph(doc: Document, img: dict[str, Any]) -> Paragraph:
    """Add an image paragraph centered on the page."""
    path = img.get('file_path', '')
    if not path or not Path(path).exists():
        return doc.add_paragraph()
    w, h = _fit_image(
        img.get('width_px') or img.get('width') or 0,
        img.get('height_px') or img.get('height') or 0,
        img.get('mode', 'auto'),
        img.get('manual_width'),
        img.get('manual_height'),
    )
    p = doc.add_paragraph()
    _clear_paragraph(p)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _para_format(p, space_before_pt=6, space_after_pt=6)
    run = p.add_run()
    try:
        run.add_picture(path, width=Inches(w), height=Inches(h))
    except Exception:
        p.add_run('[Image not found]')
    return p


def _build_blank(doc: Document) -> Paragraph:
    p = doc.add_paragraph()
    _clear_paragraph(p)
    _para_format(p, space_before_pt=0, space_after_pt=0)
    return p


def _build_observation_appendix(doc: Document, obs: dict[str, Any],
                                 label: str, serial_no: int,
                                 branch: str, letter_no: str, letter_date: str) -> None:
    """
    Build one observation appendix.
    - Description on first page.
    - Images: 2 per page. First 2 on same page as description; extra pairs on Continued pages.
    """
    images = obs.get('images', [])
    title = obs.get('title', '')
    description = obs.get('description', '')

    _build_appendix_heading(doc, label, continued=False)
    _build_appendix_ref_line(doc, branch, letter_no, letter_date, serial_no)
    _build_blank(doc)
    if description:
        _build_appendix_body_line(doc, title, description)
    _build_blank(doc)

    if not images:
        return

    # Up to 2 images on the first (description) page
    for img in images[:2]:
        _build_image_paragraph(doc, img)

    # Remaining images in groups of 2, each group on a new Continued page
    remaining = images[2:]
    for chunk_start in range(0, len(remaining), 2):
        chunk = remaining[chunk_start:chunk_start + 2]
        _build_appendix_heading(doc, label, continued=True)
        _build_appendix_ref_line(doc, branch, letter_no, letter_date, serial_no)
        _build_blank(doc)
        for img in chunk:
            _build_image_paragraph(doc, img)


def _build_chronology_appendix(doc: Document, label: str,
                                chronology_rows: list[dict[str, str]],
                                branch: str, letter_no: str, letter_date: str,
                                force_new_page: bool = True) -> None:
    """Build chronology appendix. force_new_page controls whether a page break is added."""
    p = doc.add_paragraph()
    _clear_paragraph(p)
    run = p.add_run(f'Appendix {label}')
    _set_run_font(run, name='Arial', size_pt=12, bold=True)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _para_format(p, space_before_pt=0, space_after_pt=0)
    if force_new_page:
        _add_page_break_before(p)

    _build_appendix_ref_line(doc, branch, letter_no, letter_date, 0, is_chronology=True)
    _build_blank(doc)

    table = doc.add_table(rows=1, cols=3)
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for row in table.rows:
        cells = row.cells
        cells[0].width = Inches(0.7)
        cells[1].width = Inches(1.5)
        cells[2].width = Inches(4.3)
    _set_cell(table.rows[0].cells[0], 'Ser No', bold=True, center=True)
    _set_cell(table.rows[0].cells[1], 'Date', bold=True, center=True)
    _set_cell(table.rows[0].cells[2], 'Activity', bold=True)
    for i, row_data in enumerate(chronology_rows, start=1):
        tr = table.add_row()
        _set_cell(tr.cells[0], str(i), center=True)
        _set_cell(tr.cells[1], row_data.get('event_date', ''))
        _set_cell(tr.cells[2], row_data.get('activity', ''))


# ════════════════════════════════════════════
#  Observation / iteration table
# ════════════════════════════════════════════

def _build_obs_table_iter1(table: Table, selected_rows: list[dict[str, Any]]) -> None:
    """
    Fill existing 3-column template table for Iteration I.
    Columns: S.No | Observation | Remarks
    Remarks shows "Appendix A", "Appendix B", etc.
    """
    while len(table.rows) > 1:
        _delete_row(table.rows[-1])
    for i, obs in enumerate(selected_rows, start=1):
        _clone_last_row(table)
        row = table.rows[-1]
        _set_cell(row.cells[0], f'3.{i}', center=True)
        _set_cell(row.cells[1], obs.get('title', ''))
        raw_label = obs.get('appendix_label', '')
        if obs.get('include_appendix', True) and raw_label:
            remark = raw_label if raw_label.lower().startswith('appendix') else f'Appendix {raw_label}'
        else:
            remark = '-'
        _set_cell(row.cells[2], remark, center=True)


def _build_matrix_table(doc: Document, template_table: Table,
                         history: dict[str, Any],
                         selected_rows: list[dict[str, Any]]) -> Table:
    """
    Replace the 3-col template table with a multi-iteration matrix table.
    Columns: S.No | Observation | Iter I | Iter II | ... | Remarks
    """
    letters = history.get('letters', [])
    hist_rows = history.get('rows', [])

    headers = (['S. No.', 'Observation'] +
               [f'Iteration {roman_numeral(l["iteration_no"])}' for l in letters] +
               ['Remarks'])

    new_table = doc.add_table(rows=1, cols=len(headers))
    new_table.style = 'Table Grid'
    new_table.alignment = WD_TABLE_ALIGNMENT.CENTER

    # Header row
    for j, h in enumerate(headers):
        _set_cell(new_table.rows[0].cells[j], h, bold=True, center=True)

    # Data rows
    selected_map = {int(o['observation_id']): o for o in selected_rows}
    for i, hist_row in enumerate(hist_rows, start=1):
        tr = new_table.add_row()
        obs_dict = hist_row['observation']
        obs_id = int(obs_dict['id'])
        _set_cell(tr.cells[0], str(i), center=True)
        _set_cell(tr.cells[1], obs_dict.get('title', ''))
        for j, cell_val in enumerate(hist_row['cells'], start=2):
            _set_cell(tr.cells[j], cell_val, center=True)
        # Remarks = appendix label of current iteration
        current = selected_map.get(obs_id)
        remark = ''
        if current and current.get('include_appendix', True):
            raw = current.get('appendix_label', '')
            remark = raw if raw.lower().startswith('appendix') else (f'Appendix {raw}' if raw else '')
        _set_cell(tr.cells[-1], remark, center=True)

    # Insert new table right before the old table, then delete old
    template_table._tbl.addprevious(new_table._tbl)
    template_table._tbl.getparent().remove(template_table._tbl)
    return new_table


# ════════════════════════════════════════════
#  Normalisation helpers
# ════════════════════════════════════════════

def _normalise_relations(relations: dict[str, Any]) -> dict[str, Any]:
    """Ensure all relation lists work whether items are sqlite3.Row, dict, or plain strings."""
    import sqlite3

    def _row_to_dict(item):
        """Convert sqlite3.Row or dict to dict safely."""
        if isinstance(item, sqlite3.Row):
            return dict(item)
        if isinstance(item, dict):
            return item
        return {}

    def _to_str_list(items, key):
        out = []
        for item in (items or []):
            if isinstance(item, (str, int, float)):
                v = str(item).strip()
            else:
                d = _row_to_dict(item)
                v = (d.get(key) or d.get('value') or '').strip()
            if v:
                out.append(v)
        return out

    def _to_chrono(items):
        out = []
        for item in (items or []):
            if isinstance(item, (str, int, float)):
                continue
            d = _row_to_dict(item)
            if 'event_date' in d:
                out.append({'event_date': d['event_date'], 'activity': d.get('activity', '')})
        return out

    return {
        'recipients': _to_str_list(relations.get('recipients'), 'branch_name'),
        'copytos': _to_str_list(relations.get('copytos'), 'branch_name'),
        'body_paragraphs': _to_str_list(relations.get('body_paragraphs'), 'body_text'),
        'reference_letters': _to_str_list(relations.get('reference_letters'), 'ref_text'),
        'chronology': _to_chrono(relations.get('chronology')),
    }


# ════════════════════════════════════════════
#  Main generate function
# ════════════════════════════════════════════

def generate_docx_from_letter(
    template_path: str | Path,
    output_path: str | Path,
    letter: dict[str, Any],
    relations: dict[str, Any],
    observation_payload: list[dict[str, Any]],
    history: dict[str, Any],
    style_bundle: dict[str, Any],
) -> str:
    template_path = Path(template_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    rel = _normalise_relations(relations)
    doc = Document(str(template_path))
    paras = doc.paragraphs

    iteration_no = int(letter.get('iteration_no', 1))
    branch_name = letter.get('branch_name', '')
    letter_number = letter.get('letter_number', '')
    letter_date = letter.get('letter_date', '')

    # ── Header / Footer ──
    _set_header_footer(doc, iteration_no)

    # ── Tele ──
    p = paras[_P['tele']]
    _clear_paragraph(p)
    r1 = p.add_run('Tele')
    _set_run_font(r1, 'Arial', 12, bold=False)
    r2 = p.add_run(f': {letter["tele_number"]}\t')
    _set_run_font(r2, 'Arial', 12, bold=True)

    # ── Address block ──
    _set_para_text(paras[_P['branch']], branch_name, size_pt=12)
    _set_para_text(paras[_P['apartment']], letter.get('apartment', ''), size_pt=12)
    _set_para_text(paras[_P['building']], letter.get('building', ''), size_pt=12)
    _set_para_text(paras[_P['city']], f"{letter.get('city', '')} - {letter.get('pin', '')}", size_pt=12)

    # ── Letter number / date ──
    p_ln = paras[_P['letter_no']]
    _clear_paragraph(p_ln)
    r1 = p_ln.add_run(letter_number)
    _set_run_font(r1, 'Arial', 12)
    r2 = p_ln.add_run(f'\t{letter_date}')
    _set_run_font(r2, 'Arial', 12)

    # ── Receivers ──
    receivers = rel['recipients']
    p_r1 = paras[_P['receiver1']]
    p_r2 = paras[_P['receiver2']]
    if receivers:
        _set_para_text(p_r1, receivers[0], size_pt=12)
        _set_para_text(p_r2, receivers[1] if len(receivers) > 1 else '', size_pt=12)
        anchor = p_r2
        for extra in receivers[2:]:
            anchor = _clone_paragraph_after(p_r2, anchor)
            _set_para_text(anchor, extra, size_pt=12)
    else:
        _set_para_text(p_r1, '', size_pt=12)
        _set_para_text(p_r2, '', size_pt=12)

    # ── App name ──
    p_app = paras[_P['app_name']]
    _clear_paragraph(p_app)
    prefix_run = p_app.add_run('ARCHETURE & LAYOUT VETTING OF WEB APPLICATION: ')
    _set_run_font(prefix_run, 'Arial', 12, bold=True)
    app_run = p_app.add_run(letter.get('app_name', ''))
    _set_run_font(app_run, 'Arial', 12, bold=True)
    p_app.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # ── Reference letters ──
    refs = rel['reference_letters']
    p_r1_ = paras[_P['ref1']]
    p_r2_ = paras[_P['ref2']]
    if refs:
        _set_para_text(p_r1_, refs[0], size_pt=12)
        _set_para_text(p_r2_, refs[1] if len(refs) > 1 else '', size_pt=12)
        anchor = p_r2_
        for extra in refs[2:]:
            anchor = _clone_paragraph_after(p_r2_, anchor)
            _set_para_text(anchor, extra, size_pt=12)
    else:
        _set_para_text(p_r1_, '', size_pt=12)
        _set_para_text(p_r2_, '', size_pt=12)

    # ── Body paragraphs ──
    body_texts = rel['body_paragraphs']
    p_body = paras[_P['body']]
    if body_texts:
        _set_para_text(p_body, body_texts[0], size_pt=12)
        anchor = p_body
        for extra in body_texts[1:]:
            anchor = _clone_paragraph_after(p_body, anchor)
            _set_para_text(anchor, extra, size_pt=12)
    else:
        _set_para_text(p_body, '', size_pt=12)

    # ── Intro paragraph ──
    intro = letter.get('intro_paragraph', (
        'Points observed during vetting of the application including recommendation are given '
        'in succeeding paras and a presentation of the same has been shared with application '
        'sponsor for early rectification.'
    ))
    _set_para_text(paras[_P['intro']], intro, size_pt=12)

    # ── Sign-off block ──
    _set_para_text(paras[_P['sign_name']], f'({letter.get("responsible_person", "")})', size_pt=13.5)
    _set_para_text(paras[_P['designation']], letter.get('designation', ''), size_pt=13.5)
    _set_para_text(paras[_P['appointment']], letter.get('appointment', ''), size_pt=13.5)
    # Keep "for CEO" line as-is (para 32)

    # ── Enclosure / copy lines ──
    _set_para_text(paras[_P['enclosure']], 'Enclosure : As above', size_pt=12)
    _set_para_text(paras[_P['copy_label']], 'Copy to :- ', size_pt=12)

    copytos = rel['copytos']
    p_c1 = paras[_P['copy1']]
    p_c2 = paras[_P['copy2']]
    if copytos:
        _set_para_text(p_c1, copytos[0], size_pt=12)
        _set_para_text(p_c2, copytos[1] if len(copytos) > 1 else '', size_pt=12)
        anchor = p_c2
        for extra in copytos[2:]:
            anchor = _clone_paragraph_after(p_c2, anchor)
            _set_para_text(anchor, extra, size_pt=12)
    else:
        _set_para_text(p_c1, '', size_pt=12)
        _set_para_text(p_c2, '', size_pt=12)

    # ── Observation table ──
    table = doc.tables[0]
    letters_hist = history.get('letters', [])
    is_multi_iter = len(letters_hist) > 1

    if is_multi_iter:
        _build_matrix_table(doc, table, history, observation_payload)
    else:
        _build_obs_table_iter1(table, observation_payload)

    # ── Strip template appendix paragraphs ──
    # Remove all paragraphs from index 40 onward (appendix templates)
    body_el = doc.element.body
    all_paras = doc.paragraphs  # refresh after table manipulation
    # Remove from appendix_start to end (they are template placeholders)
    while len(doc.paragraphs) > _P['appendix_start']:
        last = doc.paragraphs[-1]
        el = last._element
        if el.getparent() is not None:
            el.getparent().remove(el)
        else:
            break

    # ── Appendices ──
    chronology = rel['chronology']
    appendix_offset = 0
    selected_rows = observation_payload  # already ordered

    def _label_letter(full_label: str, offset: int) -> str:
        """Extract just the letter from 'Appendix A' → 'A', or generate from offset."""
        if full_label:
            parts = full_label.strip().split()
            if parts:
                return parts[-1]  # last word is the letter, e.g. "A" from "Appendix A"
        return appendices_label(offset)

    # Chronology appendix (optional, always first if present)
    if chronology:
        letter = _label_letter('', appendix_offset)
        appendix_offset += 1
        _build_chronology_appendix(doc, letter, chronology, branch_name, letter_number, letter_date)

    # Observation appendices
    for serial_i, obs in enumerate(selected_rows, start=1):
        if not obs.get('include_appendix', True):
            continue
        has_content = bool(obs.get('description', '').strip()) or bool(obs.get('images'))
        if not has_content:
            continue
        letter = _label_letter(obs.get('appendix_label', ''), appendix_offset)
        appendix_offset += 1
        _build_observation_appendix(
            doc, obs, letter, serial_i, branch_name, letter_number, letter_date
        )

    # ── Save ──
    doc.save(str(output_path))
    return str(output_path)
