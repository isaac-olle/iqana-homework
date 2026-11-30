class DatasetNotFoundError(Exception):
    """The dataset file does not exist."""


class DatasetFormatError(Exception):
    """The file exists but does not have the expected format."""


class LLMError(Exception):
    """The LLM provider is not configured or has failed."""


class AgentOutputError(Exception):
    """An agent's output is not valid JSON or does not meet the schema."""


class ContextError(Exception):
    """The dataset context could not be built."""
