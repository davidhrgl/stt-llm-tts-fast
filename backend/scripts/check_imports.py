"""Comprueba que los nombres de Pipecat usados por el backend existen en la versión instalada.

Uso: uv run python -m scripts.check_imports
"""

import importlib
import sys

NAMES = {
    # Transporte WebRTC local
    "pipecat.transports.smallwebrtc.transport": ["SmallWebRTCTransport"],
    "pipecat.transports.smallwebrtc.connection": ["SmallWebRTCConnection", "IceServer"],
    "pipecat.transports.smallwebrtc.request_handler": [
        "SmallWebRTCRequestHandler",
        "SmallWebRTCRequest",
        "SmallWebRTCPatchRequest",
        "ConnectionMode",
    ],
    "pipecat.transports.base_transport": ["TransportParams"],
    # VAD y fin de turno
    "pipecat.audio.vad.silero": ["SileroVADAnalyzer"],
    "pipecat.audio.vad.vad_analyzer": ["VADParams"],
    "pipecat.audio.turn.smart_turn.local_smart_turn_v3": ["LocalSmartTurnAnalyzerV3"],
    "pipecat.turns.user_turn_strategies": ["UserTurnStrategies"],
    "pipecat.turns.user_stop": ["TurnAnalyzerUserTurnStopStrategy"],
    # Servicios
    "pipecat.services.whisper.stt": ["WhisperSTTService", "Model"],
    "pipecat.services.ollama.llm": ["OLLamaLLMService"],
    "pipecat.services.piper.tts": ["PiperTTSService"],
    "pipecat.transcriptions.language": ["Language"],
    # Contexto y agregadores
    "pipecat.processors.aggregators.llm_context": ["LLMContext"],
    "pipecat.processors.aggregators.llm_response_universal": [
        "LLMContextAggregatorPair",
        "LLMUserAggregatorParams",
    ],
    # Pipeline
    "pipecat.pipeline.pipeline": ["Pipeline"],
    "pipecat.pipeline.worker": ["PipelineWorker", "PipelineParams"],
    "pipecat.workers.runner": ["WorkerRunner"],
    # Observadores y RTVI
    "pipecat.observers.base_observer": ["BaseObserver", "FramePushed"],
    "pipecat.processors.frameworks.rtvi": ["RTVIProcessor"],
    # Frames usados por las métricas
    "pipecat.frames.frames": [
        "VADUserStartedSpeakingFrame",
        "VADUserStoppedSpeakingFrame",
        "UserStoppedSpeakingFrame",
        "TranscriptionFrame",
        "LLMTextFrame",
        "TTSAudioRawFrame",
        "BotStartedSpeakingFrame",
        "InterruptionFrame",
        "LLMRunFrame",
    ],
}


def main() -> int:
    import pipecat

    print(f"Pipecat {pipecat.__version__}")
    missing = []
    for module_name, names in NAMES.items():
        try:
            module = importlib.import_module(module_name)
        except Exception as exc:  # noqa: BLE001
            missing.append(f"{module_name} ({exc})")
            continue
        for name in names:
            if not hasattr(module, name):
                missing.append(f"{module_name}.{name}")
    if missing:
        print("Faltan:")
        for item in missing:
            print(f"  - {item}")
        return 1
    print(f"OK: {sum(len(v) for v in NAMES.values())} nombres encontrados")
    return 0


if __name__ == "__main__":
    sys.exit(main())
