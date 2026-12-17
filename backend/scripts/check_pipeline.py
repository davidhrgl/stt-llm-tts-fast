"""Arma el pipeline en español y en inglés con un transporte falso (sin conexión).

Uso: uv run python -m scripts.check_pipeline
"""

import asyncio

from pipecat.processors.frame_processor import FrameProcessor

from app.pipeline import build_pipeline, create_services
from app.registry import resolve_selection


class FakeTransport:
    def input(self):
        return FrameProcessor(name="fake-input")

    def output(self):
        return FrameProcessor(name="fake-output")


async def main():
    for language in ("es", "en"):
        selection = await resolve_selection(language=language)
        pipeline = build_pipeline(FakeTransport(), create_services(selection), language)
        names = [type(p).__name__ for p in pipeline.processors]
        print(f"{language}: OK {selection.ids()} -> {' → '.join(names)}")


asyncio.run(main())
