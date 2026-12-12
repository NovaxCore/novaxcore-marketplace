# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 MaxDecapitars
"""Portable PSD helpers. Author: MaxDecapitars. Requires Python 3.11+."""
import argparse
import copy
import hashlib
import json
import os
import shutil
import tempfile
from importlib.metadata import version
from pathlib import Path

from PIL import Image, ImageCms
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer
from psd_tools.constants import ColorMode, Resource
from psd_tools.psd.image_resources import ImageResource


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def write_json(path, data):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


def select(doc, selector):
    node = doc
    for index in selector.split('/'):
        if not index.isdigit():
            raise ValueError('Use numeric layer paths from inspect, e.g. 0/1.')
        node = node[int(index)]
    return node


def require_rgb8(doc):
    if doc.depth != 8 or doc.color_mode != ColorMode.RGB:
        raise ValueError('This write helper supports 8-bit RGB documents only. Do not convert silently.')


def mask_pixels(doc, layer):
    if not layer.has_mask():
        raise ValueError('The selected layer has no pixel mask.')
    mask = layer.mask
    full = Image.new('L', doc.size, mask.background_color)
    full.paste(mask.topil(), (mask.left, mask.top))
    return full


def mask_info(doc, layer):
    if not layer.has_mask():
        return None
    image = mask_pixels(doc, layer)
    return {'bbox': list(layer.mask.bbox), 'background': layer.mask.background_color,
            'disabled': layer.mask.disabled,
            'pixels_sha256': hashlib.sha256(image.tobytes()).hexdigest(),
            'metadata_sha256': hashlib.sha256(layer._record.mask_data.tobytes()).hexdigest()}


def inspect_file(path):
    doc = PSDImage.open(path)
    def walk(parent, prefix=''):
        result = []
        for i, layer in enumerate(parent):
            selector = prefix + str(i)
            entry = {'path': selector, 'name': layer.name, 'kind': layer.kind,
                     'bbox': list(layer.bbox), 'visible': layer.visible,
                     'effective_visible': layer.is_visible(), 'opacity': layer.opacity,
                     'blend_mode': str(layer.blend_mode), 'mask': mask_info(doc, layer)}
            if layer.is_group():
                entry['children'] = walk(layer, selector + '/')
            result.append(entry)
        return result
    profile = doc.image_resources.get_data(Resource.ICC_PROFILE)
    return {'file': str(Path(path).resolve()), 'sha256': digest(path),
            'size': list(doc.size), 'depth': doc.depth, 'color_mode': str(doc.color_mode),
            'format_version': doc._record.header.version,
            'icc_sha256': hashlib.sha256(profile).hexdigest() if profile else None,
            'versions': {p: version(p) for p in ('psd-tools', 'Pillow', 'numpy')},
            'layers': walk(doc)}


def save_new(doc, output, verify=None):
    """Public save first; reopen before publishing a new file."""
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(suffix=output.suffix, dir=output.parent)
    os.close(fd)
    try:
        # psd-tools 1.27 Group.new aliases folder and end-marker channels.
        # Adding a mask appends a channel to both lists but only one record.
        # Detach the end marker only when this exact aliasing defect exists.
        repaired = False
        for layer in doc.descendants():
            if layer.is_group() and getattr(layer, '_bounding_channels', None) is layer._channels:
                count = len(layer._bounding_record.channel_info)
                if len(layer._channels) != count:
                    layer._bounding_channels = type(layer._channels)(copy.deepcopy(list(layer._channels[:count])))
                    repaired = True
        if repaired:
            doc._update_record()
        doc.save(temporary)
        check = PSDImage.open(temporary)
        if (check.size, check.depth, check.color_mode, check._record.header.version) != (doc.size, doc.depth, doc.color_mode, doc._record.header.version):
            raise ValueError('Saved document properties changed.')
        if verify is not None:
            verify(check)
        if output.exists():
            raise FileExistsError(output)
        # Exclusive creation avoids overwriting another process's result.
        with open(temporary, 'rb') as src, output.open('xb') as dst:
            shutil.copyfileobj(src, dst)
    finally:
        Path(temporary).unlink(missing_ok=True)


def preview(source, output, mode='render'):
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    doc = PSDImage.open(source)
    if mode == 'cached':
        image = doc.topil(apply_icc=True)
    else:
        image = doc.composite(ignore_preview=True, apply_icc=True)
    if image is None:
        raise ValueError('No preview available.')
    # ICC-aware RGB output is sRGB; do not attach the original AdobeRGB profile.
    kwargs = {}
    if doc.color_mode == ColorMode.RGB and doc.image_resources.get_data(Resource.ICC_PROFILE):
        kwargs['icc_profile'] = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    image.save(output, **kwargs)


def create_layers(manifest, output):
    path = Path(manifest)
    spec = json.loads(path.read_text(encoding='utf-8'))
    doc = PSDImage.new('RGBA', tuple(spec['size']), (0, 0, 0, 0))
    if Path(output).suffix.lower() == '.psb':
        doc._record.header.version = 2
    target = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB'))
    doc.image_resources[Resource.ICC_PROFILE] = ImageResource(key=Resource.ICC_PROFILE, data=target.tobytes())
    for item in spec['layers']:
        image_path = path.parent / item['image']
        with Image.open(image_path) as source:
            profile = source.info.get('icc_profile')
            pixels = source.convert('RGBA')
        if profile:
            import io
            pixels = ImageCms.profileToProfile(pixels, ImageCms.ImageCmsProfile(io.BytesIO(profile)), target, outputMode='RGBA')
        elif item.get('assume_srgb') is not True:
            raise ValueError(f'{image_path}: no ICC. Resolve the profile or explicitly set assume_srgb=true.')
        layer = PixelLayer.frompil(pixels, doc, name=item['name'], left=item.get('x', 0), top=item.get('y', 0))
        layer.visible = item.get('visible', True)
    save_new(doc, output)


def manual_copy(source, output, selector, record):
    doc = PSDImage.open(source)
    layer = select(doc, selector)
    baseline = mask_info(doc, layer)
    if baseline is None:
        raise ValueError('Select an existing pixel mask for this handoff.')
    if not layer.is_visible():
        raise ValueError('The selected layer is hidden. Prepare a visible sample first.')
    for path in (output, record):
        if Path(path).exists():
            raise FileExistsError(path)
    # Byte-identical copy: preserves effects, caches and unsupported content.
    source_hash = digest(source)
    with Path(source).open('rb') as src, Path(output).open('xb') as dst:
        shutil.copyfileobj(src, dst)
    if digest(source) != source_hash or digest(output) != source_hash:
        raise ValueError('The source changed during handoff copying; do not use this copy.')
    write_json(record, {'source_sha256': source_hash, 'copy_sha256': digest(output),
                        'size': list(doc.size), 'layer': selector, 'layer_name': layer.name,
                        'baseline_mask': baseline})


def merge_mask(edited, latest, selector, record, output):
    """Copy pixel-mask channels and metadata; preserve unrelated target changes."""
    handoff = json.loads(Path(record).read_text(encoding='utf-8'))
    donor = PSDImage.open(edited)
    doc = PSDImage.open(latest)
    require_rgb8(doc)
    require_rgb8(donor)
    if donor.size != doc.size or list(doc.size) != handoff['size']:
        raise ValueError('Canvas changed; resolve mask coordinates manually.')
    src = select(donor, handoff['layer'])
    dst = select(doc, selector)
    if src.name != handoff['layer_name'] or dst.name != handoff['layer_name']:
        raise ValueError('Layer identity changed. Inspect and resolve the handoff manually.')
    baseline = handoff['baseline_mask']
    if mask_info(doc, dst) != baseline:
        raise ValueError('The latest target mask also changed. Resolve the conflict before merging.')
    expected = mask_info(donor, src)
    if expected is None or expected == baseline:
        raise ValueError('No pixel-mask edit detected in the handoff copy.')
    source_hash, target_hash = digest(edited), digest(latest)
    # Only mask channels (-2 user, -3 real) and mask metadata are transferred.
    pairs = [(info, channel) for info, channel in zip(dst._record.channel_info, dst._channels) if int(info.id) not in (-2, -3)]
    pairs += [(copy.deepcopy(info), copy.deepcopy(channel)) for info, channel in zip(src._record.channel_info, src._channels) if int(info.id) in (-2, -3)]
    dst._record.channel_info[:] = [info for info, channel in pairs]
    dst._channels[:] = [channel for info, channel in pairs]
    dst._record.mask_data = copy.deepcopy(src._record.mask_data)
    if hasattr(dst, '_mask'):
        del dst._mask
    doc.mark_updated()
    if digest(edited) != source_hash or digest(latest) != target_hash:
        raise ValueError('An input changed while processing.')
    def verify(check):
        if mask_info(check, select(check, selector)) != expected:
            raise ValueError('Saved mask failed verification.')
        if len(list(check.descendants())) != len(list(doc.descendants())):
            raise ValueError('Layer count changed during save.')
    save_new(doc, output, verify=verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('inspect'); p.add_argument('source'); p.add_argument('--output')
    p = sub.add_parser('preview'); p.add_argument('source'); p.add_argument('output'); p.add_argument('--mode', choices=['render', 'cached'], default='render')
    p = sub.add_parser('create'); p.add_argument('manifest'); p.add_argument('output')
    p = sub.add_parser('extract-mask'); p.add_argument('source'); p.add_argument('layer'); p.add_argument('output')
    p = sub.add_parser('manual-copy'); p.add_argument('source'); p.add_argument('output'); p.add_argument('--layer', required=True); p.add_argument('--record', required=True)
    p = sub.add_parser('merge-mask'); p.add_argument('edited'); p.add_argument('latest'); p.add_argument('output'); p.add_argument('--target-layer', required=True); p.add_argument('--record', required=True)
    args = parser.parse_args()
    if args.command == 'inspect':
        data = inspect_file(args.source)
        if args.output: write_json(args.output, data)
        else: print(json.dumps(data, ensure_ascii=False, indent=2))
    elif args.command == 'preview': preview(args.source, args.output, args.mode)
    elif args.command == 'create': create_layers(args.manifest, args.output)
    elif args.command == 'extract-mask':
        if Path(args.output).exists(): raise FileExistsError(args.output)
        doc = PSDImage.open(args.source); mask_pixels(doc, select(doc, args.layer)).save(args.output)
    elif args.command == 'manual-copy': manual_copy(args.source, args.output, args.layer, args.record)
    elif args.command == 'merge-mask': merge_mask(args.edited, args.latest, args.target_layer, args.record, args.output)


if __name__ == '__main__':
    main()
