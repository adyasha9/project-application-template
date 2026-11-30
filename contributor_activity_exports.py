"""Coordinate contributor report exports: numbering, rendering and exclusive creation.

Renderers live in contributor_export_csv.py, contributor_export_png.py and
contributor_export_html.py. They are re-exported here as ``_csv_bytes``,
``_png_bytes`` and ``_html_bytes`` and resolved at call time, so callers and
tests can patch them on this module.
"""
from pathlib import Path

from contributor_export_csv import csv_bytes as _csv_bytes
from contributor_export_html import html_bytes as _html_bytes


def _png_bytes(report):
    # Imported lazily so CSV/HTML-only runs never touch matplotlib.
    from contributor_export_png import png_bytes
    return png_bytes(report)


OUTPUT_CSV = 'contributor_activity.csv'
OUTPUT_PNG = 'contributor_activity.png'
OUTPUT_HTML = 'contributor_activity.html'


def versioned_export_paths(*paths):
    """Choose the first suffix free for every requested path; preserve all previous reports.

    ``None`` entries are passed through unchanged. Returns a tuple in input order,
    e.g. ``activity.csv`` / ``activity.png`` → ``activity_3.csv`` / ``activity_3.png``.
    """
    originals = [Path(p) if p is not None else None for p in paths]
    resolved = [p.resolve() for p in originals if p is not None]
    if len(resolved) != len(set(resolved)):
        raise ValueError('Export destinations must be different')
    for path in originals:
        if path is None:
            continue
        if path.is_dir():
            raise IsADirectoryError(f'Output is a directory: {path}')
        if not path.parent.is_dir():
            raise FileNotFoundError(f'Output directory does not exist: {path.parent}')
    number = 1
    while True:
        candidates = [None if p is None else p if number == 1 else
                      p.with_name(f'{p.stem}_{number}{p.suffix}') for p in originals]
        if not any(p is not None and (p.exists() or p.is_symlink()) for p in candidates):
            return tuple(candidates)
        number += 1


def export_report(report, *, csv_path=None, png_path=None, html_path=None):
    """Number occupied destinations, render everything, then exclusively create new reports.

    All formats share one suffix. Rendering finishes before any file is created,
    so a renderer failure writes nothing. Concurrent filename collisions still fail
    safely rather than overwriting. Writes are not a multi-file transaction.
    """
    renderers = {'csv': _csv_bytes, 'png': _png_bytes, 'html': _html_bytes}
    destinations = versioned_export_paths(csv_path, png_path, html_path)
    requests = [(Path(path), renderers[kind])
                for kind, path in zip(('csv', 'png', 'html'), destinations) if path is not None]
    rendered = [(path, render(report)) for path, render in requests]
    written = []
    for path, content in rendered:
        with path.open('xb') as stream:
            stream.write(content)
        written.append(str(path))
    return written
