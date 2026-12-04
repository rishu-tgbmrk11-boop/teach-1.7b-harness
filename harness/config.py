"""Every fixed number in the harness. Grading uses exactly these values."""

MODEL = "teach-1.7b"             # Ollama model built from the kit's Modelfile (qwen3:1.7b + the settings below)
BASE_MODEL = "qwen3:1.7b"        # Ollama tag, digest 8f68893c685c (Q4_K_M, 1.4 GB)
TOKENIZER = "Qwen/Qwen3-1.7B"    # Hugging Face tokenizer used for counting
OLLAMA_MIN_VERSION = "0.40.19"   # the version the kit was tested with; any later version is fine

# Sampling, sent on every request.
TEMPERATURE = 0.6
TOP_P = 0.95
TOP_K = 20                 # set in the Modelfile (Ollama ignores it on the OpenAI endpoint)
MIN_P = 0.0                # set in the Modelfile
PRESENCE_PENALTY = 0.0
MAX_TOKENS = 2048          # per model call, thinking included

# Episode limits.
MAX_MODEL_CALLS = 25
MAX_PROMPT_TOKENS = 12000  # harness-counted prompt size (agent.prompt_size), checked before every model call
PER_MESSAGE_OVERHEAD = 8
FIXED_OVERHEAD = 1500      # chat template + tool definitions
SERVER_CONTEXT = 16384     # num_ctx in the Modelfile: always above MAX_PROMPT_TOKENS + MAX_TOKENS, so nothing is cut silently
EPISODE_SECONDS = 1800     # safety net only; laptops differ, so no task is designed around time

# Tools.
RESULT_MAX_CHARS = 4000    # longer tool results keep first 2000 + last 2000 characters
RUN_TIMEOUT_SECONDS = 30
LIST_DIR_MAX_ENTRIES = 200
READ_FILE_DEFAULT_LIMIT = 200
READ_FILE_MAX_LIMIT = 400
SEARCH_MAX_MATCHES = 50
SEARCH_MAX_FILE_BYTES = 2 * 1024 * 1024   # larger files are skipped by search
SEARCH_BINARY_SNIFF_BYTES = 8192          # a NUL byte in the first 8192 bytes = binary, skipped

# Retries for server trouble (do not count as model calls; wall-clock time still counts).
MAX_RETRIES = 8

WORKSPACE = "/workspace"

TASK_TEMPLATE = (
    "TASK:\n"
    "{instruction}\n"
    "\n"
    "Your working directory is /workspace. Call finish when you are done."
)

NO_TOOL_CALL_MESSAGE = (
    "You did not call a tool. Call a tool to continue, or call finish if the task is complete."
)

SANDBOX_IMAGE = "harness-sandbox:1"
