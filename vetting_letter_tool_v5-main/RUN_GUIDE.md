# Run Guide

## Start
1. Open a terminal in this folder.
2. Install dependencies:
   `pip install -r requirements.txt`
3. Run:
   `python app.py`
4. Open:
   `http://127.0.0.1:8000`

## What to use
- Top bar: load an existing project or start a new one by typing a new project name in the form.
- Application details: edit iteration, branch, address, letter number, and contact fields.
- Dynamic letter content: add receiver branches, copy-to branches, references, body paragraphs, and optional chronology rows.
- Observation editor: add or edit observation master data and upload default appendix images.
- Observation library and order: drag rows to set the final order, mark which observations are used, set appendix inclusion, and upload screenshots for the current letter.

## Files
- `data/app.db` stores the database.
- `uploads/` stores images.
- `generated/` is created automatically for DOCX output.
