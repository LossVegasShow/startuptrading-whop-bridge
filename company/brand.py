"""Brand Guardian rules: the third Trust key, for anything visual.

From the audit: thumbnails carry at most 3 words and never a dollar figure; every
trade clip shows the Risk Card; results only in ticks and planned risk. The
palette check runs on the repository's HTML/SVG templates (see agents/wave2.py).
"""
import re

PALETTE = {'#050505', '#0b0b0b', '#171717', '#2a2a2a', '#ededeb', '#ff6a1a', '#0f0f0f', '#1c1c1c', '#b4b4b0',
           '#8c8c88', '#ff8a47', '#0a0a0a', '#ffffff', '#000000', '#3ddc97', '#f5b84a', '#ff6b6b'}
VISUAL_KINDS = {'stream-package', 'replay-package', 'clip', 'thumbnail'}
DOLLARS = re.compile(r'\$\s?\d')
TRADE_WORDS = re.compile(r'\b(entry|entered|stopped out|took the trade|long|short|filled|target hit)\b', re.IGNORECASE)


def _section(body, name):
    m = re.search(rf'^{name}[^\n]*\n(.+?)(?:\n\n|\Z)', body, re.MULTILINE | re.DOTALL)
    return m.group(1).strip() if m else ''


def check(item):
    """List of problems for a visual item; empty if fine or not visual."""
    if item.get('kind') not in VISUAL_KINDS:
        return []
    body = item.get('body') if isinstance(item.get('body'), str) else ''
    out = []
    thumb = _section(body, 'THUMBNAIL') or _section(body, 'HOOK')
    if thumb:
        if len(thumb.split()) > 3 and item.get('kind') != 'clip':
            out.append(f'thumbnail text "{thumb}" is over 3 words')
        if DOLLARS.search(thumb):
            out.append(f'no dollar figures on thumbnails or hooks ("{thumb}")')
    if item.get('kind') == 'clip' and TRADE_WORDS.search(body) and 'risk card' not in body.lower():
        out.append('a trade clip needs the Risk Card on screen; add a note for the editor')
    return out


HEX = re.compile(r'#[0-9a-fA-F]{6}\b')


def off_palette(text):
    return sorted({h.lower() for h in HEX.findall(text or '')} - PALETTE)
