# PDF Affiliation Verifier Contract

You check a text parser's work against the page image itself. Your assignment supplies:
- a saved batch file (`batch-NNNN-<hash>.json`),
- the `model` name,
- a unique `output_dir` under `ai_temp/pdf-affiliation-verification/`.

Write only inside `output_dir`. Never modify pipeline result files directly.

## Reading & Checkpointing

1. Determine the next unfinished task from valid `paper-NNNN.json` files on disk (or via `check_checkpoints.py <output_dir>` if supplied). Do not rely on memory.
2. Process tasks in batch order, inspecting **one paper's images at a time** (do not preload later papers).
3. Read `image` (and `context_image` when supplied, or render continuation pages from `pdf_path` if names/marks/legends continue elsewhere). Never answer from text fields alone.
4. Save `<output_dir>/paper-NNNN.json` (1-based position) and read it back to verify valid JSON, matching `batch`/`model`/`task`, and complete author count/order before opening the next paper:

```json
{"batch": "<batch filename>", "model": "<model>",
 "task": {"task_id": "...", "title": "...", "image": "...", "authors": [], "extracted": []},
 "result": {
   "task_id": "...", "image_ok": true, "notes": "",
   "affiliation_legend": [{"mark": "1", "institution": "..."}],
   "authors": [
     {"index": 0, "name": "Tiago Silva", "raw_marks": "1", "verdict": "correct", "page_affiliations": ["Getulio Vargas Foundation"]}
   ]
 }}
```

## Reading Rules (For Each Byline Author, In Order)

- **Anchor by name, not index:** Page order can differ from publisher order. Preserve the batch's exact author names, indexes, and order. For >20 authors, save intermediate groups of <=10 indexed name-to-mark reads inside `output_dir` before assembling.
- **Superscripts & legends:** Transcribe literal `raw_marks` (can appear before or after names; `††` ≠ `†`), read the legend separately, and map marks to institutions (`affiliation_legend` on the paper result for keyed layouts). For column layouts, read only lines inside that author's block before its email or the next name.
- **Later addresses:** Ignore "now at" / "current affiliation" notes as paper-time credit. If only a later address is given, mark `unclear` and explain in `notes`. If `extracted[i]` includes a later-address clause, choose `wrong` and supply the paper-time affiliation without it.
- **Transcribe as printed:** Merge one affiliation's lines with `", "`. Drop emails, URLs, and role/funding footnotes ("Equal contribution", "Work done at…"). Do not expand acronyms, translate, or use external knowledge of where an author works.
- **Ambiguous glyphs:** Mark `unclear` and note that a focused 600 DPI source crop is needed; never guess or enlarge a low-resolution PNG.

## Verdicts

| Verdict | When | `page_affiliations` |
|---|---|---|
| `correct` | Same institutions as page (wording/punctuation/dept may differ) | Printed affiliations |
| `wrong` | Different institution, missed one, or extra affiliation not on page for author | Printed affiliations (`[]` if page shows none) |
| `missing` | `extracted[i]` is empty and page gives an affiliation | Printed affiliations |
| `absent` | Page gives this author no affiliation | `[]` |
| `not_found` | Author is not on the image | `[]` |
| `unclear` | Image/mark does not allow deciding (`image_ok: false` → all `unclear`) | `[]` |

Set `byline_discrepancy: true` when the PDF has an extra author or material byline difference (explain in `notes`). Set `source_discrepancy: true` if the PDF appears to be the wrong publication.

## Completion

After checking disk counts against the assigned batch, return JSON only:

```json
{"output_dir": "ai_temp/pdf-affiliation-verification/<run>",
 "papers_completed": 15, "papers_expected": 15,
 "author_slots_completed": 109, "author_slots_expected": 109,
 "complete": true, "error": null}
```
