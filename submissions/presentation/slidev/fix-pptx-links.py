"""Convert Slidev's local print-page links to PowerPoint slide jumps."""
from pathlib import Path
import os
import re
import sys
import tempfile
from urllib.parse import urlsplit
from zipfile import ZipFile
import xml.etree.ElementTree as ET

DOC_REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
REL_ID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
DRAW = '{http://schemas.openxmlformats.org/drawingml/2006/main}'


def repair(path: Path) -> int:
    replacements = {}
    fixed = 0
    with ZipFile(path) as source:
        names = set(source.namelist())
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
            slide = ET.fromstring(source.read(slide_name))
            found = set()
            for link in slide.iter(DRAW + 'hlinkClick'):
                rid = link.get(REL_ID)
                if rid in ids:
                    link.set('action', 'ppaction://hlinksldjump')
                    found.add(rid)
            if found != set(ids):
                raise ValueError(f'{slide_name}: links do not match relationships')
            replacements[relname] = ET.tostring(rels, encoding='utf-8', xml_declaration=True)
            replacements[slide_name] = ET.tostring(slide, encoding='utf-8', xml_declaration=True)
            fixed += len(ids)
        if not fixed:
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
    print(f'Restored {repair(Path(sys.argv[1]))} internal slide links')
