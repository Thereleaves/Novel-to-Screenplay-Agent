"""pytest 全局配置：把运行期数据库与产物目录指向临时位置，避免测试污染真实 data/。

必须在导入 apps.api.config 之前执行 —— pytest 会先加载本 conftest，
再加载测试模块，因此此处设置的环境变量会被 ``Settings.from_env()`` 读到。
"""
import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="nsa-test-").replace("\\", "/")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP}/test.db"
os.environ["PROJECT_DATA_DIR"] = f"{_TMP}/projects"
