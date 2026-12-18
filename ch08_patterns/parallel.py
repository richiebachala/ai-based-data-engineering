"""ch08_patterns/parallel.py: every column of a table at once."""
import asyncio
import time

from ch08_patterns.chain import describe
from scoreboard.tools import sql_rows


async def describe_table(model_name: str, slots: int) -> tuple:
    cols, _ = sql_rows(f"select * from staging.{model_name} limit 0")
    gate = asyncio.Semaphore(slots)

    async def one(col: str):
        async with gate:
            return await asyncio.to_thread(describe, model_name, col)

    start = time.monotonic()
    out = await asyncio.gather(*(one(c) for c in cols),
                               return_exceptions=True)
    return out, round(time.monotonic() - start, 1)


if __name__ == "__main__":
    import sys
    out, secs = asyncio.run(describe_table(sys.argv[1], int(sys.argv[2])))
    print(f"{len(out)} columns in {secs}s")
    for item in out:
        print(type(item).__name__, str(item)[:120].replace("\n", " "))
