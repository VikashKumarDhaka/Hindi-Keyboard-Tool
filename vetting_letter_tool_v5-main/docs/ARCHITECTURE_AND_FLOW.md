# Vetting Letter Tool — Architecture and Flow

## Purpose
A portable local application for generating vetting letters from a locked Microsoft Word template while keeping the layout, spacing, and section flow stable.

## What the app does
- Loads an existing project or starts a new one.
- Stores letter defaults locally in SQLite.
- Stores observation master data locally in SQLite.
- Accepts dynamic receiver branches, copy-to branches, reference letters, and body paragraphs.
- Supports optional chronology appendix.
- Lets the user drag observation rows to define the order used everywhere.
- Lets the user enable or disable appendix inclusion per observation.
- Supports multiple images per observation.
- Stores image files on disk and keeps only metadata and paths in the database.
- Generates DOCX files from the supplied template.
- Builds iteration history tables from prior letters in the same project.
- Keeps the UI simple and fixed to the template-driven workflow.

## High-level flow
1. Open the local web UI.
2. Choose an existing project or type a new project name.
3. Fill the application and letter fields.
4. Add receiver branches, copy-to branches, reference letters, body paragraphs, and optional chronology rows.
5. Add or edit observations in the observation editor.
6. Drag observation rows to set the final order.
7. Mark observations for use in the current letter, choose appendix inclusion, and upload current screenshots if needed.
8. Generate DOCX.
9. The app saves the letter, images, and history in SQLite plus folders on disk.
10. The generator builds the Word file from the template and prior project history.

## Data model summary
### Core tables
- `settings`
- `projects`
- `letters`
- `observations`

### Child tables
- `letter_recipients`
- `letter_copytos`
- `letter_body_paragraphs`
- `letter_reference_letters`
- `letter_chronology`
- `letter_observations`
- `letter_observation_images`
- `letter_styles`
- `observation_assets`

## Iteration history logic
The app groups letters by project. For each project, the next generated letter becomes the next iteration.

For each observation in project history:
- `-` means the observation was not present in that iteration.
- `✘` means the observation was present and still open.
- `✔` means the observation was present and mitigated.

## Appendix rules
- If chronology exists, it is Appendix A.
- Observation appendices start after chronology.
- Appendix letters skip `I`.
- Observation appendix inclusion is optional per observation.
- If an appendix spans multiple pages, the document should repeat the appendix heading as `Appendix X - Continued`.

## Security and integrity
- Images are validated before saving.
- Only allowlisted image types are accepted.
- Paths are sanitized.
- Observation titles are checked for duplicates.
- SQLite foreign keys are enabled.
- Generated files stay inside the app folder.
- Logging is written locally.

## UI layout
- Project loader block
- Application details block
- Dynamic content block
- Observation editor block
- Observation order block
- Iteration history block

## Key design principle
The Word template remains the source of truth for page layout, margins, headers, footer, table structure, and the professional look. The app only fills dynamic content and appends controlled sections.
