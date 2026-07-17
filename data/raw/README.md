# Raw documents — project folders

Each **project** is a folder under `projects/`:

```text
projects/
  <project-name>/
    admin/         # Admin-seeded baseline (ITB, MRs, standards excerpts)
    quotations/    # Vendor quotations (users can upload via UI)
    datasheets/    # Equipment / process datasheets
    reports/       # Clarifications, technical reports
```

## Roles
| Folder | Role |
|--------|------|
| `admin/` | **Baseline** — client specs, standards, rules used for evaluation |
| `quotations/`, `datasheets/`, `reports/` | **Subject** — reviewed against `admin/` |

**Analyze (default):** peer docs judged **only** against `admin/`. User specifies type/file + focus text.  
**Compare:** any two peer docs head-to-head (reports, quotations, datasheets, …), still using `admin/` as shared baseline. User picks Doc A / Doc B and writes the focus (e.g. progress vs master schedule).

## Admin workflow
1. Create `projects/<project-name>/` (or use UI/API create project).
2. Drop baseline PDFs/MD into `admin/`.
3. Call **Ingest project** so the index picks them up.

## User workflow
Select a project, upload quotations / datasheets / reports, ask questions, or run **Analyze**.
