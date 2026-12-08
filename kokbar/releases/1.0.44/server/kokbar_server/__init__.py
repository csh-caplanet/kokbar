"""콕바 1.0 서버 쪽 — 수신기 · say · 기록 · release · vendor · doctor · snippet.

Python 표준 라이브러리만 쓴다 (3.8+, kokbar.toml 은 3.11+ 의 tomllib 이 없으면 작은 내장 해석기로 읽는다).
프로토콜 v1 은 옛 수신기(관리자 앱의 note/design/admin-renewal/serve_ask.py, 2026-10-02 판)와 같다.
"""
__version__ = "1.0.44"   # 프로그램 버전 — /ping 의 server · releases/<버전>/VERSION
PROTOCOL = 1            # 수신기 프로토콜 번호 — /ping 의 v
