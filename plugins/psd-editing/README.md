# PSD Editing

Author: **MaxDecapitars**. Version: **0.1.0**.

A self-contained plugin for layered PSD/PSB workflows without Photoshop. Follows the NovaxCore Marketplace layout: Codex and Claude plugin manifests, a skill entrypoint, local references and portable scripts.

## Contents

- `.codex-plugin/plugin.json` and `.claude-plugin/plugin.json` — plugin metadata.
- `skills/psd-editing/SKILL.md` — instructions and workflow.
- `skills/psd-editing/scripts/` — runnable helpers and regression checks.
- `skills/psd-editing/requirements.txt` — tested third-party dependency versions.
- `skills/psd-editing/references/` — tools, native structures, manual handoffs and saving limitations.

## Use and share

For a standalone Codex skill, copy `skills/psd-editing` into your Codex skills directory. For a marketplace plugin, place this entire plugin folder at `plugins/psd-editing` and add the matching entries to the marketplace catalogs. Both marketplace catalogs register this plugin; publication and merging remain separate actions.

Install Python 3.11+, create an isolated environment and run `python -m pip install -r requirements.txt` from the skill directory. Then run `python scripts/test_workbench.py`. Invoke `$psd-editing` in Codex, or the plugin skill in a supporting host.

No files, scripts, fonts, artwork or settings from the original chat are needed. Python dependencies must still be installed; a self-contained skill is not a vendored Python distribution. Host image-generation tools, if desired for new illustration, are optional external capabilities, not dependencies for the PSD helpers.

## Scope

The CLI supports inspection, previews, layered raster assembly, full-canvas mask extraction, byte-identical manual-edit copies and exact pixel-mask reintegration with conflict checks. Native text, vectors, smart-object transforms and complex effects have detailed implementation guidance but no generic one-click editor. Test results do not imply Photoshop was used.

No proprietary artwork, fonts or third-party library source is included. Third-party dependencies retain their own licenses. This package does not assign a new license to the user's existing artwork.

## License

This plugin's original instructions, scripts, and documentation are licensed under the [MIT License](LICENSE), copyright (c) 2026 MaxDecapitars. The standalone skill also includes its own copy of the license. This explicit plugin license applies to this plugin; it does not change the marketplace root license or other plugins.

Third-party Python packages retain their own licenses. No dependency source, proprietary artwork, or fonts are bundled, and this license does not relicense user input files.
