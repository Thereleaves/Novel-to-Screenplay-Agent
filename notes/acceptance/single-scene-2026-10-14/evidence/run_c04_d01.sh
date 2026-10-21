#!/usr/bin/env bash
# C04: slow 场景下顺序重复 resume → 1 个 202 + 1 个 409 RESUME_ALREADY_RUNNING，一次逻辑调用
# D01: 后台执行期间 info 显示 RUNNING（job_active=true）
set -u
EV="C:/Users/huashuo/Desktop/AI小说转剧本/Novel-C-Acceptance/notes/acceptance/single-scene-2026-10-14/evidence"
BASE="http://127.0.0.1:8013"
RUN="run:acc_demo:0001"
REVIEW="line:scene:proj_acc_demo:0001:0002"
NODE="C:/Program Files/nodejs/node.exe"

echo "== accept =="
curl -s -X POST "$BASE/api/runs/$RUN/reviews/$REVIEW/accept" \
  -H "Content-Type: application/json" \
  -d '{"decision_id":"decision:acc:c04","expected_structure_artifact_id":"structure:proj_acc_demo:v1","expected_speaker_id":"char:proj_acc_demo:0002","action":"CONFIRM"}' \
  > "$EV/C04-accept.json"
grep -o '"status":"[A-Z_]*"' "$EV/C04-accept.json" | head -1

echo "== first resume (202) =="
curl -s -w "\nHTTP:%{http_code}" -X POST "$BASE/api/runs/$RUN/resume" > "$EV/C04-resume-first.json"
cat "$EV/C04-resume-first.json" | tail -1

echo "== duplicate resume (expect 409) =="
curl -s -w "\nHTTP:%{http_code}" -X POST "$BASE/api/runs/$RUN/resume" > "$EV/C04-resume-duplicate.json"
cat "$EV/C04-resume-duplicate.json"

echo "== D01: job running while provider gated =="
curl -s "$BASE/api/_acceptance/info" > "$EV/D01-info-running.json"
grep -o '"provider_logical_calls":[0-9]*\|"job_active":[a-z]*' "$EV/D01-info-running.json"

echo "== wait for completion =="
sleep 25
curl -s "$BASE/api/runs/$RUN/results" > "$EV/C04-results-final.json"
"$NODE" -e "
const fs = require('fs');
const b = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
console.log('final status:', b.run_status.status, '| screenplay:', !!b.screenplay, '| validation passed:', b.validation && b.validation.content.passed);
" "$EV/C04-results-final.json"
curl -s "$BASE/api/_acceptance/info" | grep -o '"provider_logical_calls":[0-9]*'
