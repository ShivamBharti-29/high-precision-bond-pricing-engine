class BondEngineError(Exception):
    """Base class for all engine errors."""


class ValidationError(BondEngineError):
    """Raised when an input is missing, malformed, or unsupported."""
