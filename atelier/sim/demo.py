"""검증 장부 데모 — 시뮬레이션 씨앗 하나로 장부를 채우고 허브를 켜 둔다 (브라우저 3종 확인용, Ctrl-C 로 끈다).

  python3 atelier/sim/demo.py --seed 8 --port 8799
열기: http://127.0.0.1:<포트>/ledger   (임시 폴더는 끌 때 지운다)
"""
import argparse
import shutil
import signal
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_sim as L  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=8)
    ap.add_argument('--port', type=int, default=8799)
    a = ap.parse_args()
    if not 8790 <= a.port <= 8799:
        sys.exit('데모 포트는 8790~8799')
    r = L.one(a.seed, a.port, keep=True)
    print(f'씨앗 {a.seed}: {"OK" if r["ok"] else "NG"} · 브랜치 {r.get("branches")} · 작업 {r.get("items")} · 기록 {r.get("runs")}', flush=True)
    tmp = Path(r['tmp'])
    backend = 'sqlite' if a.seed % 2 == 0 else 'jsonl'
    hub = L.start_hub(tmp, a.port, backend, tmp / 'repo')
    print(f'READY http://127.0.0.1:{a.port}/ledger · 임시 {tmp}', flush=True)
    stop = []
    signal.signal(signal.SIGTERM, lambda *_: stop.append(1))
    try:
        while not stop:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    hub.stop()
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
