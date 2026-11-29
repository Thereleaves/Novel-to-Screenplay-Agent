"""Fetch a fixed full short story and audit coverage; never calls a model."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

from scripts.prepare_natural_10k import Paragraphs, audit

REVISION = 2605389
URL = f'https://zh.wikisource.org/w/index.php?title=%E5%AD%94%E4%B9%99%E5%B7%B1&oldid={REVISION}&variant=zh-hans'
START = '鲁镇的酒店的格局，是和别处不同的'
END = '我到现在终于没有见——大约孔乙己的确死了。'


def extract(html: str) -> str:
    if not re.search(r'"wgRevisionId"\s*:\s*2605389\b', html):
        raise ValueError('SOURCE_REVISION_CHANGED')
    parser = Paragraphs()
    parser.feed(html)
    paragraphs = [p.replace('\u200b', '').strip() for p in parser.items]
    starts = [i for i, p in enumerate(paragraphs) if p.startswith(START)]
    ends = [i for i, p in enumerate(paragraphs) if p == END]
    if len(starts) != 1 or len(ends) != 1 or ends[0] - starts[0] != 12:
        raise ValueError('FULL_BODY_BOUNDARIES_CHANGED')
    selected = paragraphs[starts[0]:ends[0] + 1]
    if any(not p for p in selected):
        raise ValueError('EMPTY_BODY_PARAGRAPH')
    return '\n\n'.join(selected) + '\n'


def prepare(html: str) -> tuple[str, dict]:
    text = extract(html)
    report = audit(text)
    report.update({
        'scope': 'FULL_SHORT_STORY_NOT_TEN_THOUSAND_CHARACTERS',
        'provenance': {'title': '孔乙己', 'author': '鲁迅', 'url': URL,
            'revision': REVISION, 'ai_authored_source': False,
            'source_html_sha256': hashlib.sha256(html.encode()).hexdigest(),
            'normalization': 'Simplified display; remove U+200B page markers only; retain historical wording and quote marks; 13 body paragraphs; omit title, date and site furniture.'},
        'human_source_paragraphs': 13,
        'scene_count_is_not_forced': True,
        'paid_execution_authorized': False,
        'review_requirements': [
            'Account for every source paragraph, including background and ending; coverage is not semantic fidelity.',
            'Distinguish habitual events and separate visits; a shared tavern does not imply a single continuous scene.',
            'Ding Juren and the beating are reported, not witnessed present-scene action.',
            'Preserve repeated wine requests and nineteen-coin dialogue at distinct occurrences.',
            'Keep the ending uncertain; do not invent a witnessed death.',
            'Use third-person stage directions, no unapproved voice-over or invented physical action.',
            'Review anonymous speakers, children and narrator identity before generation.',
        ],
    })
    return text, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('OUTPUT_ALREADY_EXISTS')
    with urlopen(Request(URL, headers={'User-Agent': 'CourseProjectSourceAudit/1.0'}), timeout=30) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError('SOURCE_RESPONSE_TOO_LARGE')
    text, report = prepare(raw.decode('utf-8'))
    args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
    for name, value in {'source.txt': text, 'source.html': raw.decode('utf-8'),
                        'preflight.json': json.dumps(report, ensure_ascii=False, indent=2) + '\n'}.items():
        with (args.output / name).open('x', encoding='utf-8', newline='\n') as handle:
            handle.write(value)
        (args.output / name).chmod(0o600)
    print(json.dumps({k: report[k] for k in ('status', 'blocking_error',
        'non_whitespace_characters', 'paragraphs', 'coverage_exact_order_once', 'model_calls')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
