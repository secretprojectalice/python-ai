"""Static catalog: models learners can pick for exercises."""

from app.schemas import ModelInfo

MODELS: list[ModelInfo] = [
    ModelInfo(id="claude-haiku-5-5", name="Claude Haiku 5.5", note="Default. Fast and cheap."),
    ModelInfo(id="claude-sonnet-5-5", name="Claude Sonnet 5.5", note="Planning, multi-agent."),
    ModelInfo(id="claude-opus-5-5", name="Claude Opus 5.5", note="Most capable, most expensive."),
]
MODEL_IDS = {m.id for m in MODELS}
DEFAULT_MODEL = "claude-haiku-5-5"
