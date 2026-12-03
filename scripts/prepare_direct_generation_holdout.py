"""Freeze a project-level holdout before inspecting generated output; no calls.

Known literary text is not model-unseen. The selected local text had an input
preflight only; this does not make it a genuinely blind or 10k-character test.
"""
import json
import shutil

from scripts.prepare_natural_10k import audit
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, ROOT, FinalBudget, sha

SOURCE = ROOT / 'data/real_acceptance/natural-10k-zhufu-preflight-20261126/source.txt'
SOURCE_SHA = '3278f42c9016fd08e345ea9d2ab03b82240a765f0ea3c856c99b3b08c41448a3'
OUT = ROOT / 'data/real_acceptance/direct-generation-holdout-20261202'


def prepare():
    if sha(SOURCE) != SOURCE_SHA:
        raise ValueError('HOLDOUT_SOURCE_CHANGED')
    preflight = audit(SOURCE.read_text(encoding='utf-8'), max_chars=2000)
    implementation = {p.relative_to(ROOT).as_posix(): sha(p)
                      for folder in ('packages/agent', 'packages/prompts')
                      for p in sorted((ROOT / folder).glob('*.py'))}
    plan = {'status': 'FROZEN_NOT_EXECUTED', 'title': '祝福',
        'source_sha256': SOURCE_SHA, 'source_origin': str(SOURCE.relative_to(ROOT)),
        'eligibility': 'Project holdout candidate: only prior offline input preflight found in scripts/review records.',
        'model_unseen': False, 'ten_thousand_character_test': False,
        'new_model_calls': 0, 'budget_snapshot': FinalBudget(DIRECTORY / 'budget.sqlite').status(),
        'budget_policy': 'Future execution must use the existing cumulative <=10 CNY ledger; never reset carry or spend from this snapshot.',
        'implementation_sha256': implementation,
        'rules': ['Freeze all raw first responses, request hashes, prompt versions, usage and errors.',
                  'No sample-specific prose edits, attribution patches or narrative plans before first-pass scoring.',
                  'Normal required review gates stay enabled: a blocked gate is a blocked direct run, not success.',
                  'Count every AGENT/human acceptance, reassignment, repartition, repair request and text edit separately.',
                  'Do not silently retry a failed first response; repaired results belong to a separate successor.',
                  'If source or implementation changes, retain this plan and create a separate experiment.',
                  'Stop at first failure or budget bound; no publication or automatic merge.'],
        'metrics': {'first_response_schema_valid': None, 'first_pass_pipeline_outcome': None,
                    'source_coverage_and_order': None, 'speaker_and_narrative_layer_errors': None,
                    'manual_content_edits': None, 'review_gate_actions': None,
                    'repair_requests': None, 'export_readback': None,
                    'model_requests': None, 'charged_cny': None},
        'limitations': ['Null metrics mean unmeasured, not zero errors.',
                       'This text has 9173 non-whitespace characters, not a new 10k capacity proof.',
                       'Prompt changes and deterministic guard tests do not prove better model outputs.']}
    OUT.mkdir(mode=0o700, exist_ok=False)
    shutil.copyfile(SOURCE, OUT / 'source.txt')
    write(OUT / 'preflight.json', preflight)
    write(OUT / 'plan.json', plan)
    print(json.dumps({'directory': str(OUT), 'status': plan['status'],
                      'input_status': preflight['status'], 'chars': preflight['non_whitespace_characters'],
                      'units': len(preflight['analysis_units']), 'model_calls': 0}, ensure_ascii=False))


if __name__ == '__main__':
    prepare()
