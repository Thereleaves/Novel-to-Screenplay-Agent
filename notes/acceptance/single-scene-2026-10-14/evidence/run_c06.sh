#!/usr/bin/env bash
# C06a: provider failure → FAILED，无半套产物，安全错误（无异常内容泄漏）
# C06b: bad quote（QUOTE 不保真）→ FAILED VS1B_NORMALIZATION_FAILED，无产物
set -u
EV="C:/Users/huashuo/Desktop/AI小说转剧本/Novel-C-Acceptance/notes/acceptance/single-scene-2026-10-14/evidence"
BASE="$1"
TAG="$2"
RUN="run:acc_demo:0001"
REVIEW="line:scene:proj_acc_demo:0001:0002"
NODE="C:/Program Files/nodejs/node.exe"

echo "== [$TAG] accept =="
curl -s -X POST "$BASE/api/runs/$RUN/reviews/$REVIEW/accept" \
  -H "Content-Type: application/json" \
  -d "{\"decision_id\":\"decision:acc:$TAG\",\"expected_structure_artifact_id\":\"structure:proj_acc_demo:v1\",\"expected_speaker_id\":\"char:proj_acc_demo:0002\",\"action\":\"CONFIRM\"}" \
  > "$EV/${TAG}-accept.json"
grep -o '"status":"[A-Z_]*"' "$EV/${TAG}-accept.json" | head -1

echo "== [$TAG] resume =="
curl -s -w "\nHTTP:%{http_code}" -X POST "$BASE/api/runs/$RUN/resume" > "$EV/${TAG}-resume.json"
tail -1 "$EV/${TAG}-resume.json"

sleep 5
echo "== [$TAG] results (expect FAILED, empty artifacts) =="
curl -s "$BASE/api/runs/$RUN/results" > "$EV/${TAG}-results.json"
"$NODE" -e "
const fs = require('fs');
const b = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
console.log('status:', b.run_status.status);
console.log('error code:', b.run_status.error && b.run_status.error.code);
console.log('error message:', b.run_status.error && b.run_status.error.message);
console.log('error detail keys:', b.run_status.error && b.run_status.error.detail && Object.keys(b.run_status.error.detail));
console.log('screenplay:', b.screenplay, '| rolebooks:', b.rolebooks.length, '| validation:', b.validation);
// 安全脱敏检查：固定文案，不含异常串
const msg = (b.run_status.error && b.run_status.error.message) || '';
console.log('message is fixed text:', msg === 'Single-scene execution failed; no candidate was published.');
console.log('no sensitive payload in response:', !JSON.stringify(b).includes('injected provider outage'));
" "$EV/${TAG}-results.json"
