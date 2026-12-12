# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 MaxDecapitars
"""Run from any directory: python test_workbench.py. Author: MaxDecapitars."""
import json
import tempfile
from pathlib import Path

from PIL import Image
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer, Group
from psd_tools.constants import Resource

import psd_workbench as work


def run():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        Image.new('RGBA', (32, 24), '#7040A0').save(root / 'paint.png')
        spec = {'size': [40, 36], 'layers': [{'name': 'Portrait', 'image': 'paint.png', 'x': 4, 'y': 5, 'assume_srgb': True}]}
        (root / 'layers.json').write_text(json.dumps(spec), encoding='utf-8')
        source = root / 'source.psd'
        work.create_layers(root / 'layers.json', source)
        work.create_layers(root / 'layers.json', root / 'large.psb')
        assert PSDImage.open(root / 'large.psb')._record.header.version == 2
        doc = PSDImage.open(source)
        doc[0].create_mask(Image.new('L', (40, 36), 255), left=0, top=0)
        doc.save(root / 'masked.psd')
        source = root / 'masked.psd'
        report = work.inspect_file(source)
        assert report['size'] == [40, 36] and report['layers'][0]['name'] == 'Portrait'
        work.preview(source, root / 'render.png')
        work.preview(source, root / 'cached.png', mode='cached')
        assert Image.open(root / 'render.png').info.get('icc_profile')
        work.manual_copy(source, root / 'manual.psd', '0', root / 'handoff.json')
        assert source.read_bytes() == (root / 'manual.psd').read_bytes()
        # Build a donor with a cropped, offset, partially transparent mask and white outside.
        donor = PSDImage.new('RGBA', (40, 36), (0, 0, 0, 0))
        layer = PixelLayer.frompil(Image.new('RGBA', (32, 24), '#7040A0'), donor, name='Portrait', left=4, top=5)
        layer.create_mask(Image.new('L', (13, 11), 91), left=8, top=7)
        layer._record.mask_data.background_color = 255
        donor.save(root / 'edited.psd')
        latest = PSDImage.open(source)
        latest[0].opacity = 190  # A separate edit must survive the manual-mask merge.
        latest.save(root / 'latest.psd')
        before = work.digest(root / 'latest.psd')
        work.merge_mask(root / 'edited.psd', root / 'latest.psd', '0', root / 'handoff.json', root / 'merged.psd')
        merged = PSDImage.open(root / 'merged.psd')
        assert merged[0].opacity == 190
        assert work.mask_info(merged, merged[0]) == work.mask_info(donor, layer)
        assert work.digest(root / 'latest.psd') == before
        assert work.mask_pixels(merged, merged[0]).getpixel((0, 0)) == 255
        assert work.mask_pixels(merged, merged[0]).getpixel((8, 7)) == 91
        assert merged.image_resources.get_data(Resource.ICC_PROFILE) == latest.image_resources.get_data(Resource.ICC_PROFILE)
        try:
            work.preview(source, root / 'render.png')
        except FileExistsError:
            pass
        else:
            raise AssertionError('Existing output was overwritten.')
        try:
            work.merge_mask(source, root / 'latest.psd', '0', root / 'handoff.json', root / 'unchanged.psd')
        except ValueError as error:
            assert 'No pixel-mask edit' in str(error)
        else:
            raise AssertionError('Unchanged mask accepted.')
        try:
            work.merge_mask(root / 'edited.psd', root / 'merged.psd', '0', root / 'handoff.json', root / 'conflict.psd')
        except ValueError as error:
            assert 'also changed' in str(error)
        else:
            raise AssertionError('Concurrent target mask edit was overwritten.')
        grouped = PSDImage.new('RGBA', (40, 36), (0, 0, 0, 0))
        group = Group.new(grouped, 'Masked group')
        PixelLayer.frompil(Image.new('RGBA', (20, 20), 'white'), group, name='Content')
        group.create_mask(Image.new('L', (40, 36), 153), left=0, top=0)
        work.save_new(grouped, root / 'group-mask.psd')
        reopened = PSDImage.open(root / 'group-mask.psd')
        assert work.mask_pixels(reopened, reopened[0]).tobytes() == bytes([153]) * (40 * 36)
    print('PASS: creation, inspection, previews, lossless handoff, cropped mask merge, unrelated edits, conflict and overwrite guards.')


if __name__ == '__main__':
    run()
