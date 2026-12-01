"""Enter the shared backup key once, locally on the Ubuntu SSH terminal.

No API request, eligibility assertion, or service restart is performed here.
"""
import argparse
import getpass
import os
from pathlib import Path
import re
import sys
import tempfile

DEFAULT_PATH = "/home/koo/server/ai-fallback-budget/openai-api-key"


def save_key(path, value):
    value = value.strip()
    if not re.fullmatch(r"sk-[A-Za-z0-9_-]{20,}", value):
        raise ValueError("OpenAI API 키 형식을 확인해 주세요.")
    path = Path(path)
    if not path.is_absolute() or path.is_symlink():
        raise ValueError("키 저장 경로를 확인해 주세요.")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".openai-key-", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as target:
            target.write(value + "\n")
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description="두 서비스의 공용 OpenAI 백업 키 입력")
    parser.add_argument("--path", default=DEFAULT_PATH)
    args = parser.parse_args()
    if not sys.stdin.isatty():
        raise SystemExit("SSH 터미널에서 직접 실행해 주세요. 키를 명령어 인수나 파이프로 전달하지 마세요.")
    try:
        save_key(args.path, getpass.getpass("OpenAI portfolio API 키 (화면에 표시되지 않음): "))
    except (ValueError, OSError) as e:
        raise SystemExit(str(e)) from None
    print("공용 백업 키를 저장했습니다. 두 서비스가 같은 파일을 읽습니다.")
    print("기존 Gemini는 계속 사용합니다. GPT 무료 정산 확인 후 백업을 활성화하세요.")


if __name__ == "__main__":
    main()
