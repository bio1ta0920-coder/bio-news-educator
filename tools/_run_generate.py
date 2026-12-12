"""다시 쓰기 한 번만 돌리는 작은 실행기 (2026-12-12).

`rebuild_archive.py` 는 환경 변수에 키가 있을 때만 생성으로 넘어간다. 키를 `.env` 에
두는 쪽이 안전해서(깃에서 빠져 있다), 여기서 `.env` 를 먼저 읽어 들인 뒤 생성을 부른다.
키 값은 화면에도, 파일에도, 기록에도 쓰지 않는다 — 있는지 없는지만 본다.
"""
import os
import sys

from dotenv import load_dotenv

load_dotenv()

if not os.getenv("ANTHROPIC_API_KEY"):
    print("키를 찾지 못했습니다. (.env 에 ANTHROPIC_API_KEY 한 줄이 있어야 합니다)")
    raise SystemExit(2)

import rebuild_archive as ra  # noqa: E402  키를 넣은 뒤에 불러야 한다

ra.cmd_generate(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 4)
