#!/usr/bin/env bash
# C01: 未处理复核时请求 resume → 409 REVIEWS_OUTSTANDING，零模型调用
# C11: 空类型项目 resume → 零调用失败（复用 C01 服务端口 8010）
set -u
EV="C:/Users/huashuo/Desktop/AI小说转剧本/Novel-C-Acceptance/notes/acceptance/single-scene-2026-10-14/evidence"
BASE="http://127.0.0.1:8010"
RUN="run:acc_demo:0001"
REVIEW="line:scene:proj_acc_demo:0001:0002"

echo "== C01: fresh seeded run, resume before review =="
# 该 run 尚在 REVIEW/WAITING_REVIEW（种子状态），直接 resume 应 409
curl -s -w "\nHTTP_STATUS:%{http_code}" -X POST "$BASE/api/runs/$RUN/resume" \
  > "$EV/C01-resume-before-review.json"
cat "$EV/C01-resume-before-review.json"; echo

echo "== C01 provider calls (must be 0) =="
curl -s "$BASE/api/_acceptance/info" > "$EV/C01-provider-info.json"
grep -o '"provider_logical_calls":[0-9]*' "$EV/C01-provider-info.json"

echo "== C01 structure still WAITING_REVIEW =="
curl -s "$BASE/api/runs/$RUN/structure" > "$EV/C01-structure-after.json"
NODE="C:/Program Files/nodejs/node.exe"
"$NODE" -e "
const fs = require('fs');
const b = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
console.log('phase:', b.run_status.phase, '| status:', b.run_status.status, '| review_required:', b.run_status.review_required);
" "$EV/C01-structure-after.json"
