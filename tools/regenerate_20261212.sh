#!/bin/bash
# 뿌리를 바로잡은 글 7편을 다시 쓴다 (2026-12-12).
#
# 쓰는 법 — 인공지능 키가 들어 있는 창에서:
#   bash tools/regenerate_20261212.sh
#
# 키는 이 파일에 적지 않는다. 창에 이미 들어 있는 값만 쓴다.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PY:-/private/tmp/claude-501/s/444764067196/scratchpad/v312/bin/python}"
IDS="2026-08-07-4,2026-11-17-3,2026-11-02-3,2026-10-10-3,2026-10-29-5,2026-11-27-5,2026-12-07-5"

# 키는 창에 들어 있거나 이 폴더 .env 에 있으면 된다. 값은 아무 데도 적지 않는다.
if [ -z "${ANTHROPIC_API_KEY:-}" ] && [ ! -f .env ]; then
  echo "인공지능 키를 찾지 못했습니다 (창에도, .env 에도 없습니다)."
  exit 2
fi
if [ ! -x "$PY" ]; then
  echo "파이썬을 찾지 못했습니다: $PY"
  echo "다른 파이썬을 쓰려면:  PY=/경로/python bash tools/regenerate_20261212.sh"
  exit 2
fi

KEEP="source_first_out/_before_20261212"
mkdir -p "$KEEP"
for id in ${IDS//,/ }; do
  [ -f "source_first_out/regenerated/$id.json" ] && mv "source_first_out/regenerated/$id.json" "$KEEP/"
done
echo "옛 글 $(ls "$KEEP" | wc -l | tr -d ' ')편을 $KEEP 로 옮겼습니다 (지우지 않았습니다)."

PYTHONPATH=. "$PY" tools/_run_generate.py "$IDS" 4
# '언제 기준의 글인가'를 다시 박는다 (모든 글을 훑지만 바뀐 글만 달라진다)
PYTHONPATH=. "$PY" tools/add_as_of.py
PYTHONPATH=. "$PY" tools/build_archive.py
echo
echo "끝났습니다. 이제 저(클로드)에게 '다 돌렸어'라고 알려 주세요 — 겹침 검사와 아카이브를 확인하겠습니다."
