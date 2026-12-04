"""Seal a new independent draft after Word export; never overwrite older evidence."""
import json
import shutil
import zipfile

from scripts.prepare_zhufu_rehearsal import LIMITS, OUT, load_parent, verify_previous
from scripts.run_natural_10k_final import ROOT, sha
from scripts.verify_zhufu_rehearsal import verify


def main():
    if (OUT / 'manifest.json').exists():
        raise ValueError('PACKAGE_ALREADY_FROZEN')
    load_parent()
    verify_previous()
    if not (OUT / 'word-checks.json').is_file():
        raise ValueError('WORD_EXPORT_REQUIRED')
    shutil.copyfile(ROOT / 'scripts/verify_zhufu_rehearsal.py', OUT / 'verify_package.py')
    shutil.copyfile(ROOT / 'packages/agent/rehearsal_rolebook.py', OUT / 'rehearsal_rolebook.py')
    for name in ('prepare_zhufu_rehearsal.py', 'zhufu_rehearsal_choices.py'):
        shutil.copyfile(ROOT / 'scripts' / name, OUT / name)
    (OUT / '先读我.txt').write_text(
        '《祝福》全文试排稿 v2 · 2026-12-04\n\n'
        '先读 word/祝福-全文试排稿-v2.docx 或同名HTML。另有10份角色稿，含婆婆和阿牛的无台词稿。\n'
        'v2补齐角色无台词场次、末次发言后的反应；对手台词只供接戏，不是本角色的台词。\n'
        '角色关联为显式编辑判断，并不表示片段内每一刻都在场；群众、母子、庙祝等临时人物需导演分配。\n'
        '只有两处正文措辞改动：四叔“没有多加挽留”，秋季标题恢复“大约”；见revision-changes.json。\n'
        '改编与来源说明.txt 单独保留被分流的叙述、原候选及编辑理由，不混进演员正文。\n'
        'parent-state.json 内含109段冻结原文、接受的分析和完整原候选，可复算包内绑定。\n'
        'plan/projection 为逐块去向；report/edited-body-literal-coverage 是本稿的新检查。\n'
        '字面覆盖仍是 REVIEW_REQUIRED，因压缩与分流，不是全文无损签收。\n'
        '解压后运行 python -I verify_package.py；它只验证文件、来源绑定、台词和Word文本。\n'
        'historical_parent_manifest_sha256 仅为旧实验定位信息，不是必须联网取得的验收依据。\n\n'
        + '\n'.join(LIMITS) + '\n\n0模型调用；未提交、推送或发布。\n', encoding='utf-8')
    manifest = {'schema': 'zhufu-rehearsal-package-v2', 'files': {
        p.relative_to(OUT).as_posix(): sha(p) for p in sorted(OUT.rglob('*')) if p.is_file()}}
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    result = verify(OUT)
    target = OUT.parent / '祝福-全文试排稿-v2-20261204.zip'
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED) as archive:
        for p in sorted(OUT.rglob('*')):
            if p.is_file():
                archive.write(p, p.relative_to(OUT))
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None:
            raise ValueError('ZIP_CRC_FAILED')
    print(json.dumps({**result, 'archive': str(target), 'sha256': sha(target)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
