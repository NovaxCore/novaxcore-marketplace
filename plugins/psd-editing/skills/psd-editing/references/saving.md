# Saving, cached composites and transparency

## Two separate deliverables

A PSD stores editable structures and a composite/cache. One reader may show the cache while another recalculates text, transforms and styles. Verify them separately. A correct cache does not prove editability or cross-editor rendering parity.

The helper uses the public save API, reopens its temporary result and refuses to overwrite outputs. Save can update the composite using psd-tools' renderer; inspect it for unsupported effects. Preserve a known-good original. Do not overwrite a destination whose hash changed after inspection.

## Low-level composite writing

Use only when the public save path cannot meet the explicit requirement. Earlier work used `_update_record`, layer-info alpha signaling, `_merged_alpha` and `image_data.set_data` for new **8-bit RGB documents with RGBA composites**. This is version-sensitive and is not a recipe for every PSD/PSB, CMYK or 16/32-bit document.

In that specific workflow, cached RGB was white-matted alongside independent alpha: `rgb_cache = rgb * alpha + 255 * (1 - alpha)`. Do not apply this twice or alter original layer channels with it. The sign of the layer count and merged-alpha state affected transparency signaling. Check the installed implementation and a small known-good fixture before changing flags, channel count or header data.

This advanced workaround is documented rather than installed as an automatic hook: blindly patching every document would damage unsupported formats. An agent implementing it must include its task-specific regression fixture and reopen/render comparison. Do not silently flatten when it fails.

## Group-mask serialization failure and included fix

The bundled regression reproduced a new-group mask failure with psd-tools 1.27.0: the saved file reopened with `ValueError: ... is not a valid Compression`. `Group.new` shared the same channel list between the group and its closing marker; adding a mask extended both channel lists, but only the group record declared the added channel.

`save_new` detects this exact shared-list/count mismatch, detaches the closing-marker channels using its declared count and rebuilds the records before public save. It does not modify unrelated groups. The regression creates, saves and reopens a masked group and compares exact mask values. This is a targeted compatibility repair, not a universal channel-rewrite hook.

If it recurs and public save is insufficient, the verified workaround was:
1. Save and reopen the valid document without that group mask, retaining a composite already calculated with the intended mask effect.
2. Attach the exact mask to the reopened group and update the layer/channel records.
3. Preserve/restore the valid composite only when its intended appearance is still exactly unchanged.
4. Save to a different file, reopen, check all channels and compare exact mask pixels before accepting it.

Do not remove the mask or flatten merely to silence the error. Keep the last valid output if no valid save can be demonstrated.

## Final checks

Verify format version, dimensions, mode/depth, ICC, layer kinds/count, visibility, hidden guides, fonts, text, blends, mask samples/metadata and embedded resources. Inspect transparency, contours, material highlights and type at usage scale and in critical 100% crops.

Compare alpha and visible premultiplied RGB for transparent images; hidden RGB alone is not a visual mismatch. For lossless exports, reopen and compare intended pixels plus ICC. Investigate differences rather than raising tolerances until they pass.

Test a copy in the intended editor when available, especially after EngineData, native warp, effect or smart-object changes. State honestly when validation was limited to Python and cached/rendered previews. No script in this package claims full Photoshop fidelity.
