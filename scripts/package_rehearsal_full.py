"""Package the detached draft without overwriting any earlier evidence."""
import json
import shutil
import zipfile
from pathlib import Path

from scripts.prepare_rehearsal_full import LIMITS, OUT
from scripts.verify_rehearsal_package import sha, verify


def main():
    if (OUT / 'manifest.json').exists():
        raise ValueError('PACKAGE_ALREADY_FROZEN')
    shutil.copyfile(Path(__file__).with_name('verify_rehearsal_package.py'), OUT / 'verify_package.py')
    (OUT / '先读我.txt').write_text(
        '《孤独者》全文试排初稿 · 2026-12-03\n\n'
        '先看 word/孤独者-全文试排稿.docx，或同名HTML。另有5份角色稿。\n'
        '改编与来源说明.txt 单独保存背景、删节和依据，不混入演员正文。\n'
        'parent-state.json 保存完整v3父状态及冻结原文；plan/projection记录本次逐块去向。\n'
        '解压后可运行 python -I verify_package.py。验证包内一致性，不验证文学保真或实际分页。\n\n'
        + '\n'.join(LIMITS) + '\n\n未调用模型；未提交、推送或发布。\n', encoding='utf-8')
    manifest = {'schema': 'rehearsal-package-v1', 'files': {
        p.relative_to(OUT).as_posix(): sha(p.read_bytes()) for p in sorted(OUT.rglob('*')) if p.is_file()}}
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(verify(OUT), ensure_ascii=False))
    archive = OUT.parent / '孤独者-全文试排初稿-20261203.zip'
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(OUT.rglob('*')):
            if path.is_file():
                bundle.write(path, path.relative_to(OUT))
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None
    print(json.dumps({'archive': str(archive), 'sha256': sha(archive.read_bytes())}, ensure_ascii=False))


if __name__ == '__main__':
    main()
