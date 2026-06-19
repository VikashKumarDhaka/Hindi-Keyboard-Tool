# Vetting Letter Tool

Portable local app for generating vetting letters from the supplied Word template.

## Run
1. Install Python 3.11+.
2. Open a terminal in this folder.
3. Install dependencies:
   `pip install -r requirements.txt`
4. Start the app:
   `python app.py`
5. Open:
   `http://127.0.0.1:8000`

## Storage
- `data/app.db` stores all metadata.
- `uploads/` stores screenshots.
- `generated/` stores final DOCX files.

## Notes
- The template file is locked at `template/Application Vetting Letter Format.docx`.
- The architecture guide is in `docs/ARCHITECTURE_AND_FLOW.md`.
