"""Keep Slidev's inline presenter notes aligned with the shared storyboard."""
from pathlib import Path
import html
import re

HERE = Path(__file__).resolve().parent
STORYBOARD = HERE.parent / 'storyboard.md'
SLIDES = HERE / 'slides.md'


def sync() -> int:
    storyboard = STORYBOARD.read_text(encoding='utf-8')
    sections = re.split(r'(?m)^## \d+\. .*$', storyboard)[1:]
    titles = re.findall(r'(?m)^## \d+\. (.*)$', storyboard)
    notes = []
    for number, section in enumerate(sections, 1):
        match = re.search(r'\*\*Speaker notes\*\*\s*(.*?)\s*\*\*Sources\*\*', section, re.S)
        if not match or not match.group(1).strip() or '-->' in match.group(1):
            raise ValueError(f'Missing or invalid storyboard notes for slide {number}')
        notes.append(match.group(1).strip())
    text = SLIDES.read_text(encoding='utf-8')
    pattern = re.compile(r'(<!-- Slide (\d+):[^\n]*-->\s*\n<div class="deck-canvas">.*?</div>\s*\n\s*<!--\n)(.*?)(\n-->)', re.S)
    found = 0
    def replace(match):
        nonlocal found
        found += 1
        if found > len(notes) or int(match.group(2)) != found:
            raise ValueError('Slide and storyboard order differ')
        frame = re.search(r'<DeckFrame\b[^>]*?(?<![\w-])title="([^"]*)"', match.group(1))
        if not frame or (found > 1 and html.unescape(frame.group(1)) != titles[found - 1]):
            raise ValueError(f'Slide {found} title differs from the storyboard')
        return match.group(1) + notes[found - 1] + match.group(4)
    updated = pattern.sub(replace, text)
    if found != len(notes) or not found:
        raise ValueError(f'Slide/storyboard count mismatch: {found} vs {len(notes)}')
    if updated != text:
        SLIDES.write_text(updated, encoding='utf-8')
    return found


if __name__ == '__main__':
    print(f'Synchronized {sync()} presenter notes from storyboard.md')
