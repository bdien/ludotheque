import api.internalconfig


def __getattr__(name: str) -> api.internalconfig.Config:
    "Lazy load config, to avoid loading it at import time"
    if name == "config":
        from api.internalconfig import get_config

        return get_config()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
