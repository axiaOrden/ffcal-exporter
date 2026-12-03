import os


# OpenAI-compatible endpoint; override for a remote or proxied LM Studio.
LMSTUDIO_URL = os.getenv(
    "LMSTUDIO_URL",
    "http://127.0.0.1:1234/v1/chat/completions",
)

MODEL = "lfm2.5-2.6b-sft-fable5-glint"

TEMPERATURE = 0.2

MAX_TOKENS = 1500
