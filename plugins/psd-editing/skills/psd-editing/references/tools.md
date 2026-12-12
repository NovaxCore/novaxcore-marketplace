# Included tools

Author: MaxDecapitars. Run commands from the skill directory, or use an absolute path to `scripts/psd_workbench.py`. Inputs are never overwritten; choose a fresh output name. Helpers use psd-tools' public save/render path except for the explicitly verified mask-channel transfer. Rendering is not a guarantee of Photoshop parity.

## Inspect and preview

```sh
python scripts/psd_workbench.py inspect input.psd --output inventory.json
python scripts/psd_workbench.py preview input.psd cached.png --mode cached
python scripts/psd_workbench.py preview input.psd rendered.png --mode render
```

`inspect` reports a nested layer tree with numeric paths such as `0/1`. Inspect the new file again after reordering layers. Cached mode displays the stored document composite; render mode asks psd-tools to recomposite visible layers. Effects that its renderer does not support require editor validation or an explicit custom renderer. RGB previews with a known input profile are converted by the library and tagged sRGB; unprofiled files stay unprofiled rather than being silently reinterpreted.

## Assemble raster artwork as separate layers

```sh
python scripts/psd_workbench.py create layers.json layered.psd
```

Example `layers.json` (image paths relative to the JSON file):

```json
{
  "size": [1200, 1400],
  "layers": [
    {"name": "Portrait", "image": "portrait.png", "x": 40, "y": 50, "assume_srgb": true},
    {"name": "Border", "image": "border.png", "x": 0, "y": 0, "assume_srgb": true}
  ]
}
```

The helper appends layers in bottom-to-top order, preserves image alpha and converts known ICC profiles to sRGB. `assume_srgb` is an explicit user/project decision for unprofiled images, not a default. This command creates **pixel layers**, not editable typography, vectors or smart objects. Choose `.psb` when PSB is needed and verify the saved format through `inspect`; do not casually change an existing document's format.

## Manual pixel-mask handoff

```sh
python scripts/psd_workbench.py extract-mask input.psd 0/1 full-mask.png
python scripts/psd_workbench.py manual-copy input.psd edit-mask.psd --layer 0/1 --record handoff.json
# After the user saves edit-mask.psd, inspect the latest master again.
python scripts/psd_workbench.py merge-mask edit-mask.psd latest.psd integrated.psd --target-layer 0/1 --record handoff.json
```

`extract-mask` writes the pixel component to a full-canvas grayscale PNG. Inspection hashes stored pixel samples, including those outside the canvas, so the hash can change even when this PNG looks identical.

`manual-copy` makes a byte-identical copy and records the original pixel mask. Select an effectively visible layer with a simple pixel mask in an 8-bit RGB document. Combined or vector masks require manual integration. Choose distinct paths for the copy and record.

`merge-mask` copies only pixel-mask channels and metadata into the latest master. Both inputs must share the same format (PSD or PSB) and canvas size. It checks layer name, kind and positive layer ID when recorded, and rejects unchanged edits or conflicting target masks. If IDs are absent, verify the selected paths carefully, especially for duplicate names. Other handoff changes require separate review.

Schema 2 records use the stored mask samples. For an older record, preserve the edited copy and run `manual-copy` on the untouched original using fresh destinations. Use the new record with the existing edited copy. If the original is unavailable, compare the revisions manually.

Keep `handoff.json` alongside the working copies. It records hashes and dimensions, not private project paths. Preserve the edited copy after integration. Inspect the output and compare a fresh preview; passing the structural check does not establish cross-editor rendering parity.

## Regression checks

```sh
python scripts/test_workbench.py
```

Checks generate temporary synthetic artwork and exercise PSD/PSB document creation, ICC-aware previews, inspection, byte-identical handoffs, cropped/offset mask integration, preservation of an unrelated opacity change, valid new-group mask serialization, and refusal to overwrite outputs or conflicting masks. They do not need fonts, sample PSDs, internet access or assets from the original project. They do not test every Photoshop effect.
