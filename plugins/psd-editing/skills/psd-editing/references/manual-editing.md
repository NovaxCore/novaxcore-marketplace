# Manual-edit copies and reintegration

## When to provide a copy

Provide one when the user wants to paint masks, adjust contours, selections, positions or fine details by hand. Offer it when repeated programmatic attempts leave an irregular edge, hair/clothing overlap, gemstone surface selection or small cleanup unsatisfactory. A mask refinement does not require regenerating an entire illustration.

Start from the latest revision and use a new descriptive filename such as `Design - edit portrait mask.psd`. Never overwrite the master or a handoff copy the user already edited. Keep the relevant artwork visible, retain its source pixels, preserve native layers and use a shared editable mask for shared variants only when that structure saves correctly.

Explain the exact file link, group/layer name and whether to select the **mask thumbnail** or the **image thumbnail**. For masks, white reveals, black hides and gray partially reveals. State the intended scope and where to save. Do not make the user handle descriptors or JSON; the baseline record is for the agent.

The bundled `manual-copy` command supports existing pixel masks and produces an unchanged copy. For other handoffs, retain an untouched baseline plus hashes and an inventory of intended edits. No previous chat or external helper is needed.

## When the user says they are done

Inspect the named copy and compare its hash and edited element with the baseline. If no relevant change is found, locate the recent save or ask where it was saved. Do not claim an unchanged mask was applied.

Integrate only the intended change into the **latest master**, not the entire older handoff document. Text, colors, icons and transforms may have changed elsewhere while the user worked. Inspect unexpected additional edits and resolve ambiguity before discarding or merging them.

For pixel masks preserve sample values, offset, cropped bounds, outside/background color, disabled/density/feather/link properties as relevant. Do not resize, threshold or smooth by default. If canvas dimensions or coordinate systems changed, resolve alignment explicitly. Combined pixel/vector masks require treating each component separately.

The bundled `merge-mask` command transfers pixel-mask channels and metadata and checks for competing target-mask edits. It does not merge vector masks, moved artwork or arbitrary manual layer changes. Use the technical instructions for those cases and disclose their validation limits.

Keep the user's edited copy intact and save a new integrated revision. Reopen, compare exact mask samples and metadata, and inspect its effect on the current artwork. Show a contextual preview before generating a full batch unless the user already requested that batch. A manual handoff is not authorization to publish or approval of unrelated variants.
