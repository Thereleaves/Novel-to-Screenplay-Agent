"""Serve the original application with an explicitly bounded live provider.

Shares data/live/usage.sqlite with the chapter demo; never resets its allowance.
The optional local console prompt never writes the API key to disk.
"""
from __future__ import annotations

import argparse
import getpass
import os
from pathlib import Path
import threading

ROOT = Path(__file__).resolve().parents[1]


def create_app(directory: Path, *, prompt_key: bool = False, port: int = 8002, frontend_dist: Path | None = None, init_budget: bool = False):
    directory = directory.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    os.environ['DATABASE_URL'] = 'sqlite:///' + (directory / 'main.sqlite').as_posix()
    os.environ['PROJECT_DATA_DIR'] = str(directory / 'projects')

    from fastapi import Request
    from fastapi.responses import FileResponse, JSONResponse
    from fastapi.staticfiles import StaticFiles
    from apps.api.main import app
    from apps.api import single_scene_runner
    from scripts.serve_chapter_demo import DemoProvider
    from scripts.run_capacity_200k import SettledBudget

    budget = SettledBudget(directory / 'usage.sqlite')
    if init_budget and not budget.path.exists() and not any(directory.iterdir()):
        budget.create(8_500_000)
    if not budget.path.exists():
        raise RuntimeError('Existing data/live/usage.sqlite is required; no automatic budget reset')
    if budget.status()['prior_reserved_cny'] != 8.5:
        raise RuntimeError('Expected original 1.50 CNY allowance')
    credentials = {'key': os.environ.get('DEEPSEEK_API_KEY', '').strip()}

    def provider_factory():
        if not credentials['key']:
            raise RuntimeError('Local model key has not been entered')
        return DemoProvider(budget, credentials['key'])

    single_scene_runner._default_provider_factory = provider_factory
    from apps.api.fulltext_bridge import install_fulltext
    install_fulltext(app, directory, provider_factory)

    @app.middleware('http')
    async def guard(request: Request, call_next):
        origin = request.headers.get('origin')
        if origin and origin != str(request.base_url).rstrip('/'):
            return JSONResponse(status_code=403, content={'detail': 'Cross-origin requests are not allowed'})
        if request.method == 'POST' and (request.url.path.endswith('/runs/analyze')
                or request.url.path.endswith('/resume') or request.url.path.endswith('/structure-review/continue')
                or request.url.path.endswith('/draft/start')
                or (request.url.path.startswith('/api/fulltext/') and request.url.path.endswith('/commands'))):
            if not credentials['key']:
                return JSONResponse(status_code=503, content={'detail': '请先在本机启动窗口输入模型密钥，再开始解析。'})
        return await call_next(request)

    @app.get('/api/demo-status')
    def demo_status():
        status = budget.status()
        return {'configured': bool(credentials['key']), 'model': 'deepseek-flash',
                'budget_cny': 1.5, 'used_cny': round(status['accounted_cny'] - status['prior_reserved_cny'], 6),
                'attempts': status['new_attempts'], 'settled_attempts': status['settled_attempts'],
                'invoice_verified': False}

    dist = frontend_dist or ROOT / 'apps/web/dist'
    app.mount('/assets', StaticFiles(directory=dist / 'assets'), name='main-assets')

    app.mount('/files', StaticFiles(directory=dist / 'files'), name='archive-files')

    @app.get('/{path:path}')
    def frontend(path: str):
        if path.startswith(('api/', 'experimental/')):
            return JSONResponse(status_code=404, content={'detail': 'Not found'})
        if path in ('archive.json','scenes.json'):
            return FileResponse(dist / path)
        return FileResponse(dist / 'index.html')

    if prompt_key and not credentials['key']:
        def read_key():
            print(f'Original frontend: http://127.0.0.1:{port}/projects', flush=True)
            print('Enter the DeepSeek key locally. Hidden input; never saved to disk.', flush=True)
            value = getpass.getpass('DEEPSEEK_API_KEY: ').strip()
            if value:
                credentials['key'] = value
                print('Model key configured. Keep this window open.', flush=True)
            else:
                print('No key supplied. Model calls remain disabled.', flush=True)
        threading.Thread(target=read_key, name='local-key-input', daemon=True).start()
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8002)
    parser.add_argument('--prompt-key', action='store_true')
    parser.add_argument('--dist', type=Path)
    parser.add_argument('--init-budget', action='store_true', help='Initialize the local 1.50 CNY ledger in an empty data/live directory')
    args = parser.parse_args()
    os.chdir(ROOT)
    import uvicorn
    uvicorn.run(create_app(ROOT / 'data/live', prompt_key=args.prompt_key, port=args.port, frontend_dist=args.dist, init_budget=args.init_budget),
                host='127.0.0.1', port=args.port, access_log=False, log_level='warning')


if __name__ == '__main__':
    main()
