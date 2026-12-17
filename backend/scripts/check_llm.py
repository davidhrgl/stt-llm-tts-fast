"""Mide el primer token del LLM con el modelo ya cargado y comprueba que no hay <think>.

Usa los mismos parámetros que el servicio de Pipecat (API /v1 de Ollama,
`reasoning_effort: "none"`).

Uso: uv run python -m scripts.check_llm [qwen3:1.7b | qwen3:4b-instruct]
"""

import asyncio
import sys
import time

from openai import AsyncOpenAI

from app.registry import OLLAMA_URL

MODEL = sys.argv[1] if len(sys.argv) > 1 else "qwen3:1.7b"
QUESTIONS = {"es": "¿Qué tiempo hace normalmente en Madrid en verano?", "en": "What is the capital of Japan?"}


async def ask(client: AsyncOpenAI, question: str) -> tuple[float, str]:
    start = time.perf_counter()
    first = None
    text = []
    stream = await client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": "Answer in one short sentence."},
            {"role": "user", "content": question},
        ],
        stream=True,
        reasoning_effort="none",
    )
    async for chunk in stream:
        delta = chunk.choices[0].delta.content if chunk.choices else None
        if delta:
            first = first or time.perf_counter()
            text.append(delta)
    return (first - start) * 1000, "".join(text)


async def main():
    client = AsyncOpenAI(base_url=f"{OLLAMA_URL}/v1", api_key="ollama")
    await ask(client, "hola")  # carga el modelo en memoria
    ok = True
    for lang, question in QUESTIONS.items():
        ttft, text = await ask(client, question)
        # Un modelo que razona deja "</think>" aunque no llegue la etiqueta de apertura.
        has_think = "<think>" in text or "</think>" in text
        ok &= ttft < 1000 and not has_think
        print(f"{lang}: primer token {ttft:.0f} ms · <think>: {has_think} · {text!r}")
    sys.exit(0 if ok else 1)


asyncio.run(main())
