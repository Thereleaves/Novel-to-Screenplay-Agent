#!/usr/bin/env bash
# C03/C09 验收用例：CONFIRM accept → resume → 等 COMPLETED → results 三类产物
set -u
EV="C:/Users/huashuo/Desktop/AI小说转剧本/Novel-C-Acceptance/notes/acceptance/single-scene-2026-10-14/evidence"
BASE="http://127.0.0.1:8010"
RUN="run:acc_demo:0001"
REVIEW="line:scene:proj_acc_demo:0001:0002"

echo "== C03 accept (CONFIRM) =="
curl -s -X POST "$BASE/api/runs/$RUN/reviews/$REVIEW/accept" \
  -H "Content-Type: application/json" \
  -d '{"decision_id":"decision:acc:0001","expected_structure_artifact_id":"structure:proj_acc_demo:v1","expected_speaker_id":"char:proj_acc_demo:0002","action":"CONFIRM"}' \
  > "$EV/C03-accept-confirm.json"
head -c 300 "$EV/C03-accept-confirm.json"; echo

echo "== C09 resume =="
curl -s -X POST "$BASE/api/runs/$RUN/resume" > "$EV/C09-resume-202.json"
head -c 200 "$EV/C09-resume-202.json"; echo

sleep 4
echo "== C09 results =="
curl -s "$BASE/api/runs/$RUN/results" > "$EV/C09-results.json"
NODE="C:/Program Files/nodejs/node.exe"
"$NODE" -e "
const fs = require('fs');
const body = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
console.log('status:', body.run_status.status, '| phase:', body.run_status.phase);
console.log('screenplay:', body.screenplay && body.screenplay.artifact_id);
console.log('rolebooks:', body.rolebooks.map(r => r.artifact_id));
console.log('validation:', body.validation && body.validation.artifact_id, 'passed:', body.validation && body.validation.content.passed);
" "$EV/C09-results.json"

echo "== provider info =="
curl -s "$BASE/api/_acceptance/info" > "$EV/C09-provider-info.json"
cat "$EV/C09-provider-info.json"; echo
