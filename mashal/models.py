"""Registry of all tables. Feature packages add their model modules to MODEL_MODULES."""

import importlib

MODEL_MODULES = (
    "mashal.core.models",
    "mashal.core.content_models",
    "mashal.library.models",
    "mashal.reading_check.models",
    "mashal.ops.models",
    "mashal.ai.models",
    "mashal.helpdesk.models",
)

for _name in MODEL_MODULES:
    try:
        importlib.import_module(_name)
    except ModuleNotFoundError as exc:
        if exc.name is None or not _name.startswith(exc.name):
            raise
