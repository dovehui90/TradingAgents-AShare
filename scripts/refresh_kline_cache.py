"""刷新本地选股神器 K 线缓存到最新交易日。

从 data/screener_cache/*.parquet 提取已有股票代码，逐个 get_kline 重抓（前复权）。
tushare adj_factor 限流 200 次/分，固定 2 并发（约 60-120 次/分在配额内）。

用法：.venv/bin/python scripts/refresh_kline_cache.py
"""
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# 确保项目根可导入 tradingagents
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tradingagents.screener.cache import CACHE_DIR, get_kline  # noqa: E402


def main() -> None:
    symbols: list[str] = []
    for p in sorted(CACHE_DIR.glob("*.parquet")):
        code, suffix = p.stem.split("_")
        symbols.append(f"{code}.{suffix}")

    total = len(symbols)
    print(f"[refresh] 共 {total} 只股票，2 并发开始刷新", flush=True)

    ok = 0
    fail = 0
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {pool.submit(get_kline, s): s for s in symbols}
        for i, fut in enumerate(as_completed(futures), 1):
            try:
                df = fut.result(timeout=180)
                if df is not None and not df.empty:
                    ok += 1
                else:
                    fail += 1
            except Exception:
                fail += 1
            if i % 100 == 0:
                print(f"[refresh] {i}/{total} ok={ok} fail={fail}", flush=True)

    print(f"[refresh] 完成 ok={ok} fail={fail}", flush=True)


if __name__ == "__main__":
    main()
