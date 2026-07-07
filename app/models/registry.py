from importlib import import_module

MODEL_MODULES = (
    "app.models.user",
    "app.models.refresh_token",
    "app.models.conversation",
    "app.models.message",
)


def load_models() -> None:
    for module in MODEL_MODULES:
        import_module(module)
