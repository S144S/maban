import asyncio
import sys

from pydantic import ValidationError

from app.config import Settings

from .bootstrap import open_ai_engine
from .public import AiEngineError


async def main() -> int:
    try:
        settings = Settings()
        async with open_ai_engine(settings) as engine:
            if engine is None:
                print("AI is disabled. Set MABAN_AI_PROVIDER first.", file=sys.stderr)
                return 1
            reply = await engine.generate("فقط با یک کلمهٔ فارسی به من سلام کن.")
    except (ValidationError, ValueError, AiEngineError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(reply)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
