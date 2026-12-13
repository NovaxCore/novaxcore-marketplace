---
name: psd-editing
license: MIT
description: Inspect, create and edit layered PSD/PSB documents without Photoshop. Preserve editable layers, masks, native text, effects, smart objects, color profiles and previews; prepare manual-edit copies and integrate the user's changes. Use when working with PSD or PSB files.
metadata:
  author: MaxDecapitars
  version: "0.1.0"
---

# PSD Editing

Author: **MaxDecapitars**.

Work on the document structure, not just its flattened appearance. This folder includes its own Python tools, dependency declaration, technical references and regression checks. It requires no previous chat, project, private artwork, installed companion skill or machine-specific path. Third-party Python packages are installed from `requirements.txt`; they are not bundled or reimplemented.

## Set up

Use Python 3.11+ and an isolated environment when the project does not already supply one. From this skill's directory:

```sh
python -m venv .venv
# Activate .venv using the command for the current shell.
python -m pip install -r requirements.txt
python scripts/test_workbench.py
```

All paths in these instructions are relative to this skill unless stated otherwise. If invoking a helper from elsewhere, use its absolute location. User input files and output destinations are explicit arguments. Do not update a working project environment blindly. The dependency versions are the tested baseline, not a claim that every newer release is compatible.

Read [references/tools.md](references/tools.md) for executable commands and input schemas. Use the included helpers for inspection, cached/rendered previews, raster-layer document assembly, exact mask extraction, manual handoffs and mask integration. Native typography, vector construction, smart-object transforms and complex effects require task-specific edits using [references/native-editing.md](references/native-editing.md); the helpers do not pretend to be a full Photoshop replacement.

## Inspect before editing

Run `inspect` and examine a cached preview. Record the input hash, PSD/PSB version, dimensions, mode, depth, ICC, layer tree, visibility, blend modes, clipping, masks and linked resources. Numeric layer selectors come from this actual file; they are not stable identifiers across arbitrary revisions. Compare at the intended display size and at 100% for critical detail.

Preserve the original by default and write versioned outputs. Recheck the input before replacing an authorized destination. An existing generator or script is not safe to rerun on a final master merely because its name looks relevant.

The write helpers support **8-bit RGB** documents. Read-only inspection is broader. Do not silently convert CMYK, high-depth images, color modes or PSD/PSB versions to fit a helper. Preserve the document format unless a conversion is requested and validated.

## Preserve actual editability

- Separate artwork, native text, symbols, masks, effects and variants where those divisions support real edits. Empty duplicates and renamed bitmaps do not establish editability.
- New illustrated artwork may remain an intact raster layer. State which parts are raster and which are independently editable. Do not claim to have recovered individual painted objects automatically.
- Preserve native text data, fonts, style runs, bounds, transformations and warps. Painting letters into a preview does not create editable text.
- Preserve actual embedded/linked smart-object content, identifiers and placement transforms. Adding smart-object tags to a bitmap is not proof of a functioning smart object.
- Keep clipping relationships, group properties, masks and resources when moving or duplicating layers. Inspect effect blocks on both layers and groups.
- Leave a useful initial selection of variants and a visible sample when a sample is expected; hide guides. Do not ship an apparently empty document because its example subject is hidden.

The artistic specification comes from the user's project. Do not impose a particular canvas, frame margin, palette, character list or naming convention. When new raster illustration is needed, use an available image-generation/editing tool or the user's chosen artwork workflow; the PSD helper itself only assembles and manipulates document structure.

## Color and composition

Resolve each source ICC before compositing. Convert into a common working space; assigning a profile and converting pixel values are different operations. Do not fix a missing profile by increasing saturation. If a source has no profile, resolve its interpretation against project evidence before declaring it sRGB. Preserve the original and embed the intended ICC explicitly in document/export outputs.

Honor stacking order, inherited visibility, group/layer opacity, blend modes, masks, clipping and effects. A loop of `alpha_composite` calls is not a general PSD compositor. Use a compatible renderer or a documented effect-specific implementation. Distinguish a stored composite from a fresh layer render; a cached image can be stale.

## Manual editing by the user

Offer a separate editable copy when requested or when precise contours, irregular masks, overlaps or fine cleanup would benefit from direct human work. Do not interrupt routine edits that can be completed correctly. Follow [references/manual-editing.md](references/manual-editing.md).

Identify the exact file, group/layer and thumbnail to edit. Keep the sample visible. Explain white/reveal and black/hide for masks and ask the user to save the copy. Record the baseline so a later edit can be detected.

When the user returns, incorporate only the intended edited element into the **latest** master. Do not replace newer work with the entire older handoff file. Preserve manual mask samples, offsets, outside color and flags exactly; do not regenerate, smooth or threshold them. If both masks changed, resolve the conflict instead of overwriting either one. Show the integrated preview before extending to a whole collection unless that extension was already requested.

## Save and validate

Read [references/saving.md](references/saving.md) for caches, transparency, lower-level serialization and the previously observed group-mask failure.

Save to a new file, reopen it, and verify document properties, layer kinds, native text, masks, effects, profiles, actual embedded resources and initial visibility. Compare the saved composite to the intended output. A PSD that parses successfully may still render incorrectly or recalculate differently in another editor.

For user-approved masks, verify exact mask values and relevant metadata. For transparent previews compare alpha and visible premultiplied color, not hidden RGB. Reopen lossless exports and check pixels plus ICC. Inspect text, contours, highlights, relief and transparency visually.

Test a copy in the user's editor when available. Do not claim Photoshop, Photopea or another editor was tested if only Python was used. Disclose material render limitations rather than flattening silently to conceal them.

Deliver the layered PSD/PSB and requested previews with local links. Summarize changes, real editability, raster components, validation and any specific limitation. Local edits do not authorize uploads, publication or sending files.
