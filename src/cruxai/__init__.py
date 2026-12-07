"""cruxai: a local-first LLM router."""

from os import environ

# LiteLLM downloads its model cost data when it loads, unless this variable is set.
# cruxai sends requests only to the configured providers, so it uses the bundled copy.
# Set it here, before a module can import LiteLLM.
environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
