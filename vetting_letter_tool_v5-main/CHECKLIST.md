# Vetting Letter Tool — Development Checklist

## Core Requirements
- [x] DOCX generation matching template format (Arial 12pt, correct margins, headers)
- [x] Appendix heading with page break before (Appendix A, B... skipping I)
- [x] Appendix ref line centered, 13.5pt
- [x] Appendix body: Title bold + tab + description (matching template para 43)
- [x] Observation table: 3-col for Iter-1, matrix for Iter-2+
- [x] Header: RESTRICTED on all pages; ITERATION - <Roman> on first page
- [x] Images centered, auto-fit to usable width (6.562 in)
- [x] Multiple images per appendix — extra images on new page with 'Continued'
- [x] Chronology appendix optional (Appendix A if present, else starts at A)
- [x] Skip letter 'I' in appendix labels (A..H, J, K...)

## Iteration Logic
- [x] Re-generating same iteration updates DB (upsert_letter) — no duplicates
- [x] History matrix shows unique columns per iteration (deduplication in get_project_letters)
- [x] Mitigated observations from previous iterations are locked in UI
- [x] Mitigated lock: upload disabled, action controls disabled, appendix disabled

## Multi-Application Support
- [x] Multiple projects stored separately in DB (projects table)
- [x] Load existing project populates all fields from latest iteration
- [x] Edit project modal (name, app_name, branch_name)
- [x] Delete project (cascade deletes all letters/data)
- [x] Project switcher in top bar

## File Handling
- [x] Generated DOCX sent as browser download (not stored on server)
- [x] Upload images stored in uploads/ folder, paths in DB
- [x] Temp token system: /tmp/vlt_dl_<token>.docx cleaned up after download

## UI/UX
- [x] Step-by-step guided workflow (4 steps)
- [x] Step sidebar with progress indicators
- [x] Observation library collapsible with inline editor
- [x] Drag-and-drop observation ordering
- [x] Live document preview panel on Step 4
- [x] Dynamic repeater rows (receivers, copytos, references, body, chronology)
- [x] Toggle switch for chronology enable/disable
- [x] Per-row image mode (auto/manual) with hidden manual fields
- [x] Locked rows for mitigated observations (visual indicator + disabled controls)
- [x] Observation count in sidebar and generate button

## Database (SQLite, 3NF)
- [x] projects, letters, letter_recipients, letter_copytos, letter_body_paragraphs
- [x] letter_reference_letters, letter_chronology, letter_styles
- [x] letter_observations, letter_observation_images, observation_assets
- [x] Unique index on letters(project_id, iteration_no)
- [x] WAL mode, foreign keys enforced

## Security & Robustness
- [x] Path traversal protection on static/uploads
- [x] Image validation (PIL verify + sanitize)
- [x] Max upload 10MB per image
- [x] Form parsing without cgi module (custom multipart parser)
- [x] No temp files left on server (download token auto-deleted)
