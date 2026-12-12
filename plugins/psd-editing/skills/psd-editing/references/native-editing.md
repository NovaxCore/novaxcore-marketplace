# Native structures and advanced editing

Author: MaxDecapitars. These are implementation instructions for task-specific scripts, not a promise that the included CLI implements Photoshop's full feature set.

## API and version boundaries

Use the installed version's public API first. The bundled baseline is psd-tools 1.27.0; inspect the environment before using newer APIs. References:
- https://psd-tools.readthedocs.io/en/latest/usage.html
- https://psd-tools.readthedocs.io/en/latest/reference/psd_tools.api.layers.html

Latest documentation may describe functions absent from the pinned release. Retest before changing dependency versions. Copying only `_record` and `_channels` between documents may omit identities, links or document resources; use a supported deep-copy API where available, otherwise transfer and verify the complete resource graph.

## Native text

Prefer supported type APIs. A donor-based `TySh` edit must keep descriptor text, EngineData editor text, paragraph/style-run lengths, font resources, font sizes, fill, justification, bounds, placement transform and warp consistent. Multiple styled runs cannot be reduced to the first run without losing formatting.

Verify the installed font and its actual PostScript name; do not silently substitute. Raster glyphs are a preview, not native text. A glyph-by-glyph curve generated in Pillow may differ from Photoshop's native warp: validate both or disclose the approximation.

For a rotation around a pivot, update both the linear transform and translated origin. Rotating only cached pixels or only the transform angle can make text jump on recalculation. Preserve kerning, accents and multiline behavior where present.

## Layer effects and vectors

Inspect effects on groups and children. Check `lfxs`, `lfx2` and `lmfx` as applicable; absence of one key does not mean absence of effects. Copy a compatible donor descriptor without modifying the donor, disable unrelated effects deliberately and set units, angles, depth, size, colors, opacity and gradient stops explicitly.

Keep a matching raster preview if the renderer does not support a native effect, while retaining the native descriptor. Do not fake native effects by naming baked pixels as editable styles.

A vector shape needs its native path/mask and fill data, not just a painted polygon. Validate normalized coordinates, bounds, clipping and cache alignment. A manually painted selection should not be replaced by an approximate polygon.

## Smart objects

Preserve embedded/linked bytes, unique identifiers, document link blocks, placement descriptors and intrinsic dimensions. Do not depend on a missing external file or embed unrelated data outside the user's request.

Update `Trnf`, `nonAffineTransform` and associated placement information when used by the document. Changing a raster cache alone does not update intelligent content. Reopen and inspect actual resource bytes, then test editor recalculation if available. If the result is merely raster, label it honestly and keep the original resource separately.

## Masks and blending

A cropped mask has its own bounds and outside color. To export a full-canvas representation, initialize an L image with that background and paste mask pixels at `(left, top)`. Preserve flags, density, feather and links when relevant. Pixel and vector masks are distinct and may combine.

Specify offsets explicitly when creating masks: defaults can follow the layer rather than the document. The bundled merge helper copies both user/real pixel-mask channels (-2/-3) and native mask metadata; it deliberately leaves unrelated target structures alone. Coordinate mismatches and competing edits are conflicts, not reasons to smooth or flatten.

For a Color blend, preserve the underlying luminosity and respect clipping. HSV recoloring or painting an opaque RGB fill is not equivalent to every native Color blend. A custom W3C implementation must handle luminosity extrema and ClipColor. Compare it against the required appearance.
