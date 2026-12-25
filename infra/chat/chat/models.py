"""Models that can answer, with the prices of eu-north-1 on 25 December 2026 (USD per million)."""

from .agent import Model

# The first is the one in use; the others were compared on tests/chat/domande.json.
MODELS = {
    "qwen": Model("qwen.qwen3-235b-a22b-2507-v1:0", 0.22, 0.88),
    "nova": Model("eu.amazon.nova-2-lite-v1:0", 0.363, 2.992, 0.09075),
    "deepseek": Model("deepseek.v3.2", 0.74, 2.22),
    "gpt-oss": Model("openai.gpt-oss-120b-1:0", 0.15, 0.60),
}
