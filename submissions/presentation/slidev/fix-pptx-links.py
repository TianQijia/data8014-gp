"""Restore Slidev slide links and editable reference cards."""
from pathlib import Path
import os
import re
import sys
import tempfile
import html
from copy import deepcopy
from urllib.parse import urlsplit
from zipfile import ZipFile
import xml.etree.ElementTree as ET

DOC_REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
REL_ID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
DRAW = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
PRES = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
PACKAGE_REL = '{http://schemas.openxmlformats.org/package/2006/relationships}'


def chamfer(props, width, height, cut, tile=False):
    """Replace an exported rectangle with an editable, straight-edged path."""
    geom = props.find(DRAW + 'prstGeom')
    if geom is None or geom.get('prst') != 'rect':
        return False
    points = ([(cut, 0), (width, 0), (width, height), (cut, height),
               (0, height-cut), (0, cut)] if tile else
              [(cut, 0), (width-cut, 0), (width, cut), (width, height-cut),
               (width-cut, height), (cut, height), (0, height-cut), (0, cut)])
    custom = ET.Element(DRAW + 'custGeom')
    for name in ('avLst', 'gdLst', 'ahLst', 'cxnLst'):
        ET.SubElement(custom, DRAW + name)
    ET.SubElement(custom, DRAW + 'rect', {'l': '0', 't': '0', 'r': 'r', 'b': 'b'})
    paths = ET.SubElement(custom, DRAW + 'pathLst')
    path = ET.SubElement(paths, DRAW + 'path', {'w': str(width), 'h': str(height)})
    for index, (x, y) in enumerate(points):
        command = ET.SubElement(path, DRAW + ('moveTo' if index == 0 else 'lnTo'))
        ET.SubElement(command, DRAW + 'pt', {'x': str(x), 'y': str(y)})
    ET.SubElement(path, DRAW + 'close')
    index = list(props).index(geom)
    props.remove(geom)
    props.insert(index, custom)
    return True


def restore_clipped_cards(slides, scale):
    """Replace source-marked card pictures or rectangles with editable paths.

    Slidev rasterizes CSS clip-path. Match only the explicit reference-card and
    reference-tile source elements, on their own slide and at their exact bounds.
    """
    source = Path(__file__).with_name('slides.md').read_text(encoding='utf-8')
    blocks = re.split(r'(?=<!-- Slide \d+:)', source)[1:]
    strict = len(slides) == len(blocks)
    pattern = re.compile(
        r'<div class="obj shape reference-(card|tile)" style="'
        r'left:([\d.]+)px;top:([\d.]+)px;width:([\d.]+)px;height:([\d.]+)px;'
        r'background:#([0-9A-Fa-f]+);border:[\d.]+px solid (#[0-9A-Fa-f]+|transparent);')
    dirty = set()
    for number, block in enumerate(blocks, 1):
        name = f'ppt/slides/slide{number}.xml'
        if name not in slides:
            continue
        tree = slides[name].find('.//' + PRES + 'spTree')
        for kind, x, y, w, h, color, border in pattern.findall(block):
            bounds = [round(float(value) * scale) for value in (x, y, w, h)]
            candidates = []
            for child in tree:
                if child.tag not in (PRES + 'pic', PRES + 'sp'):
                    continue
                transform = child.find(PRES + 'spPr/' + DRAW + 'xfrm')
                if transform is None:
                    continue
                if child.tag == PRES + 'sp':
                    props = child.find(PRES + 'spPr')
                    fill = props.find(DRAW + 'solidFill/' + DRAW + 'srgbClr')
                    if fill is None or fill.get('val', '').upper() != color.upper():
                        continue
                    if props.find(DRAW + 'custGeom') is None and props.find(DRAW + 'prstGeom') is None:
                        continue
                off, ext = transform.find(DRAW + 'off'), transform.find(DRAW + 'ext')
                actual = [int(off.get('x')), int(off.get('y')), int(ext.get('cx')), int(ext.get('cy'))]
                if all(abs(a - b) <= 2 for a, b in zip(actual, bounds)):
                    candidates.append((child, transform))
            if len(candidates) > 1:
                raise ValueError(f'{name}: ambiguous clipped card bounds {bounds}')
            if not candidates:
                if strict:
                    raise ValueError(f'{name}: missing source-marked card at {bounds}')
                continue
            picture, transform = candidates[0]
            if picture.tag == PRES + 'sp':
                props = picture.find(PRES + 'spPr')
                if props.find(DRAW + 'custGeom') is not None:
                    continue
                if not chamfer(props, bounds[2], bounds[3], round(5 * scale), tile=(kind == 'tile')):
                    raise ValueError(f'{name}: unsupported source-marked card shape')
                dirty.add(name)
                continue
            shape = ET.Element(PRES + 'sp')
            nv = ET.SubElement(shape, PRES + 'nvSpPr')
            old_nv = picture.find(PRES + 'nvPicPr/' + PRES + 'cNvPr')
            ET.SubElement(nv, PRES + 'cNvPr', {'id': old_nv.get('id'), 'name': f'Editable reference {kind}'})
            ET.SubElement(nv, PRES + 'cNvSpPr')
            ET.SubElement(nv, PRES + 'nvPr')
            props = ET.SubElement(shape, PRES + 'spPr')
            props.append(deepcopy(transform))
            geom = ET.SubElement(props, DRAW + 'prstGeom', {'prst': 'rect'})
            ET.SubElement(geom, DRAW + 'avLst')
            fill = ET.SubElement(props, DRAW + 'solidFill')
            ET.SubElement(fill, DRAW + 'srgbClr', {'val': color.upper()})
            line = ET.SubElement(props, DRAW + 'ln', {'w': str(round(scale))})
            if border == 'transparent':
                ET.SubElement(line, DRAW + 'noFill')
            else:
                stroke = ET.SubElement(line, DRAW + 'solidFill')
                ET.SubElement(stroke, DRAW + 'srgbClr', {'val': border[1:].upper()})
            chamfer(props, bounds[2], bounds[3], round(5 * scale), tile=(kind == 'tile'))
            index = list(tree).index(picture)
            tree.remove(picture)
            tree.insert(index, shape)
            dirty.add(name)
    return dirty


def restore_overview_links(slides, source_zip, replacements, slide_width, slide_height):
    """Keep the original Slidev overview picture and restore its source links."""
    source = Path(__file__).with_name('slides.md').read_text(encoding='utf-8')
    blocks = re.split(r'(?=<!-- Slide \d+:)', source)[1:]
    matches = [(i, block) for i, block in enumerate(blocks, 1)
               if 'name="transformer-study-map.svg"' in block]
    if not matches:
        return set()
    if len(matches) != 1:
        raise ValueError('Overview source marker is ambiguous')
    number, block = matches[0]
    name = f'ppt/slides/slide{number}.xml'
    if name not in slides:
        return set()
    anchors = re.findall(
        r'<a class="obj map-source" href="([^"]+)"[^>]*style="'
        r'left:([\d.]+)px;top:([\d.]+)px;width:([\d.]+)px;height:([\d.]+)px;"', block)
    if len(anchors) != 2:
        raise ValueError('Expected two overview source links')
    tree = slides[name].find('.//' + PRES + 'spTree')
    relname = f'ppt/slides/_rels/slide{number}.xml.rels'
    rels = ET.fromstring(replacements.get(relname, source_zip.read(relname)))
    ids = {rel.get('Id') for rel in rels}
    linked = {rel.get('Id'): rel.get('Target') for rel in rels
              if rel.get('Type') == DOC_REL + 'hyperlink'}
    existing = set()
    for shape in tree:
        if shape.tag != PRES + 'sp':
            continue
        prop = shape.find(PRES + 'nvSpPr/' + PRES + 'cNvPr')
        link = prop.find(DRAW + 'hlinkClick') if prop is not None else None
        if link is not None and link.get(REL_ID) in linked:
            existing.add(linked[link.get(REL_ID)])
    used = [int(el.get('id')) for el in tree.iter(PRES + 'cNvPr') if el.get('id', '').isdigit()]
    next_id = max(used, default=0) + 1
    changed = False
    for index, (encoded, x, y, w, h) in enumerate(anchors, 1):
        url = html.unescape(encoded)
        if url in existing:
            continue
        n = 1
        while f'rId{n}' in ids:
            n += 1
        rid = f'rId{n}'
        ids.add(rid)
        ET.SubElement(rels, PACKAGE_REL + 'Relationship', {'Id': rid, 'Type': DOC_REL + 'hyperlink', 'Target': url, 'TargetMode': 'External'})
        overlay = ET.Element(PRES + 'sp')
        nv = ET.SubElement(overlay, PRES + 'nvSpPr')
        prop = ET.SubElement(nv, PRES + 'cNvPr', {'id': str(next_id), 'name': f'Overview source link {index}'})
        next_id += 1
        ET.SubElement(prop, DRAW + 'hlinkClick', {REL_ID: rid})
        ET.SubElement(nv, PRES + 'cNvSpPr')
        ET.SubElement(nv, PRES + 'nvPr')
        props = ET.SubElement(overlay, PRES + 'spPr')
        transform = ET.SubElement(props, DRAW + 'xfrm')
        ET.SubElement(transform, DRAW + 'off', {'x': str(round(float(x) * slide_width / 960)), 'y': str(round(float(y) * slide_height / 540))})
        ET.SubElement(transform, DRAW + 'ext', {'cx': str(round(float(w) * slide_width / 960)), 'cy': str(round(float(h) * slide_height / 540))})
        geom = ET.SubElement(props, DRAW + 'prstGeom', {'prst': 'rect'})
        ET.SubElement(geom, DRAW + 'avLst')
        ET.SubElement(props, DRAW + 'noFill')
        ET.SubElement(ET.SubElement(props, DRAW + 'ln'), DRAW + 'noFill')
        tree.append(overlay)
        changed = True
    if not changed:
        return set()
    replacements[relname] = ET.tostring(rels, encoding='utf-8', xml_declaration=True)
    return {name}


def repair(path: Path) -> int:
    """Repair the deck atomically; return the number of restored slide links."""
    replacements = {}
    fixed = 0
    with ZipFile(path) as source:
        names = set(source.namelist())
        slides = {name: ET.fromstring(source.read(name)) for name in names
                  if re.fullmatch(r'ppt/slides/slide\d+\.xml', name)}
        dirty_slides = set()
        for relname in sorted(names):
            match = re.fullmatch(r'ppt/slides/_rels/(slide\d+\.xml)\.rels', relname)
            if not match:
                continue
            slide_name = 'ppt/slides/' + match.group(1)
            rels = ET.fromstring(source.read(relname))
            ids = set()
            for rel in rels:
                if rel.get('Type') != DOC_REL + 'hyperlink':
                    continue
                target = urlsplit(rel.get('Target', ''))
                destination = re.fullmatch(r'slide-(\d+)', target.fragment)
                if (target.hostname not in ('localhost', '127.0.0.1', '::1')
                        or target.path != '/print' or not destination):
                    continue
                number = int(destination.group(1))
                if f'ppt/slides/slide{number}.xml' not in names:
                    raise ValueError(f'Link target slide {number} is missing')
                ids.add(rel.get('Id'))
                rel.set('Type', DOC_REL + 'slide')
                rel.set('Target', f'slide{number}.xml')
                rel.attrib.pop('TargetMode', None)
            if not ids:
                continue
            found = set()
            for link in slides[slide_name].iter(DRAW + 'hlinkClick'):
                rid = link.get(REL_ID)
                if rid in ids:
                    link.set('action', 'ppaction://hlinksldjump')
                    found.add(rid)
            if found != ids:
                raise ValueError(f'{slide_name}: links do not match relationships')
            replacements[relname] = ET.tostring(rels, encoding='utf-8', xml_declaration=True)
            dirty_slides.add(slide_name)
            fixed += len(ids)

        # Source-marked card geometry is restored without touching neighboring
        # chart marks, lines, or the map's circular callouts.
        size = ET.fromstring(source.read('ppt/presentation.xml')).find(PRES + 'sldSz')
        scale = int(size.get('cx')) / 960
        dirty_slides.update(restore_overview_links(slides, source, replacements, int(size.get('cx')), int(size.get('cy'))))
        dirty_slides.update(restore_clipped_cards(slides, scale))
        for name in dirty_slides:
            replacements[name] = ET.tostring(slides[name], encoding='utf-8', xml_declaration=True)
        if not replacements:
            return 0
        with tempfile.NamedTemporaryFile(dir=path.parent, suffix='.pptx', delete=False) as temp:
            temp_path = Path(temp.name)
        try:
            with ZipFile(temp_path, 'w') as output:
                for item in source.infolist():
                    output.writestr(item, replacements.get(item.filename, source.read(item.filename)))
        except BaseException:
            temp_path.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp_path, path)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise
    return fixed


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python fix-pptx-links.py DECK.pptx')
    print(f'Restored {repair(Path(sys.argv[1]))} internal slide links; checked overview links and editable cards')
