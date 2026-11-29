"""Offline segmentation audit, with explicit public-source fetch; no model calls."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

from packages.agent.chapter_units import plan_chapter_units
from packages.infra.parsing import parse_text

URL = 'https://zh.wikisource.org/w/index.php?title=%E5%AD%A4%E7%8D%A8%E8%80%85&oldid=2943737&variant=zh-hans'
START = '我和魏连殳相识一场'
END = '我的心地就轻松起来，坦然地在潮湿的石路上走，月光底下。'


class Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []
        self.current = None
        self.tag = None

    def handle_starttag(self, tag, attrs):
        if tag in {'p', 'h2'}:
            self.current = []
            self.tag = tag

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == self.tag and self.current is not None:
            value = ''.join(self.current).strip()
            if tag == 'p' or value in {'一', '二', '三', '四', '五'}:
                self.items.append(value)
            self.current = None
            self.tag = None


def extract(html):
    parser = Paragraphs()
    parser.feed(html)
    starts = [i for i, p in enumerate(parser.items) if p.startswith(START)]
    ends = [i for i, p in enumerate(parser.items) if p.endswith(END)]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise ValueError('SOURCE_BOUNDARIES_CHANGED')
    start = starts[0]
    if start > 0 and parser.items[start - 1] == '一':
        start -= 1
    return '\n\n'.join(parser.items[start:ends[0] + 1]) + '\n'


def audit(text, max_chars=6000):
    document = parse_text(text, filename='chapter-experiment.txt')
    failure = None
    try:
        units = plan_chapter_units(document.spans, max_chars=max_chars, split_long_chapters=True)
    except ValueError as exc:
        if str(exc) not in {'CHAPTER_QUOTE_BOUNDARY_AMBIGUOUS', 'CHAPTER_ATOMIC_GROUP_TOO_LARGE'}:
            raise
        units = ()
        failure = str(exc)
    ids = [span.id for span in document.spans]
    covered = [sid for unit in units for sid in unit.source_span_ids]
    if failure is None and (covered != ids or len(set(covered)) != len(ids)):
        raise ValueError('SOURCE_COVERAGE_CHANGED')
    return {
        'status': 'BLOCKED_INPUT_PREFLIGHT' if failure else 'OFFLINE_INPUT_PREFLIGHT_ONLY',
        'blocking_error': failure, 'model_calls': 0,
        'source_utf8_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(),
        'unicode_characters_with_whitespace': len(text),
        'non_whitespace_characters': sum(not c.isspace() for c in text),
        'cjk_unified_ideographs': sum('\u4e00' <= c <= '\u9fff' for c in text),
        'ten_thousand_non_whitespace_characters': sum(not c.isspace() for c in text) >= 10000,
        'paragraphs': len(ids), 'analysis_units': [u.metadata('natural-10k') for u in units],
        'coverage_exact_order_once': failure is None, 'max_unit_chars': max_chars,
        'generation_verified': False, 'quality_accepted': False,
        'paid_execution_authorized': False,
        'limits': ['Character counts are not model tokens.',
                   'Deterministic input segmentation does not prove successful generation.',
                   'Known literary text is not a blind quality benchmark.'],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--source', type=Path, help='Existing UTF-8 source, offline')
    source.add_argument('--fetch', action='store_true', help='Fetch only the fixed public literary source')
    parser.add_argument('--output', type=Path, help='New directory only; never overwrite evidence')
    args = parser.parse_args(argv)
    if args.output is not None and args.output.exists():
        parser.error('OUTPUT_ALREADY_EXISTS')
    if args.fetch:
        request = Request(URL, headers={'User-Agent': 'CourseProjectSourceAudit/1.0'})
        with urlopen(request, timeout=30) as response:
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError('SOURCE_RESPONSE_TOO_LARGE')
        html = raw.decode('utf-8')
        if re.search(r'"wgRevisionId"\s*:\s*2943737\b', html) is None:
            raise ValueError('SOURCE_REVISION_CHANGED')
        text = extract(html)
        if [p for p in text.split('\n\n') if p in {'一', '二', '三', '四', '五'}] != ['一', '二', '三', '四', '五']:
            raise ValueError('SOURCE_SECTION_HEADINGS_CHANGED')
        provenance = {'url': URL, 'revision': 2943737, 'author': '鲁迅', 'title': '孤独者',
                      'source_kind': 'HUMAN_AUTHORED_LITERARY_FULL_BODY',
                      'ai_authored_source': False, 'source_html_sha256': hashlib.sha256(raw).hexdigest(),
                      'normalization': 'Simplified display; paragraph text and five original section headings; blank-line separators and trailing newline; excludes title, date and site furniture.'}
    else:
        text = args.source.read_text(encoding='utf-8')
        provenance = {'source_kind': 'USER_SUPPLIED_LOCAL_TEXT', 'authorship_verified': False}
    result = {**audit(text), 'provenance': provenance}
    if args.output is not None:
        args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
        files = {'source.txt': text, 'preflight.json': json.dumps(result, ensure_ascii=False, indent=2) + '\n'}
        for name, content in files.items():
            path = args.output / name
            with path.open('x', encoding='utf-8', newline='\n') as handle:
                handle.write(content)
            path.chmod(0o600)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2 if result['blocking_error'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
