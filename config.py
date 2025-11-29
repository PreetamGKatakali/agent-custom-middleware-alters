"""
Configuration management for the middleware application.
Loads configuration from environment variables with sensible defaults.
"""
import os
from typing import Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""
    
    # LiteLLM Configuration
    LITELLM_API_KEY: str = os.getenv("LITELLM_API_KEY", "")
    LITELLM_BASE_URL: str = os.getenv("LITELLM_BASE_URL", "https://litellm-dev.sangria.tech/")
    LITELLM_MODEL: str = os.getenv("LITELLM_MODEL", "sangria_reasoning_claude")
    
    # Teams Webhook Configuration
    TEAMS_WEBHOOK_URL: str = os.getenv("TEAMS_WEBHOOK_URL", "")
    
    # Middleware Configuration
    HALLUCINATION_THRESHOLD: float = float(os.getenv("HALLUCINATION_THRESHOLD", "0.7"))
    MAX_REQUESTS_PER_WINDOW: int = int(os.getenv("MAX_REQUESTS_PER_WINDOW", "2"))
    WINDOW_MINUTES: int = int(os.getenv("WINDOW_MINUTES", "1"))
    MAX_TOKENS: int = int(os.getenv("MAX_TOKENS", "10"))
    
    # Logging Configuration
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    @classmethod
    def validate(cls) -> None:
        """Validate that required configuration values are set."""
        required_vars = [
            ("LITELLM_API_KEY", cls.LITELLM_API_KEY),
            ("TEAMS_WEBHOOK_URL", cls.TEAMS_WEBHOOK_URL),
        ]
        
        missing = [var_name for var_name, var_value in required_vars if not var_value]
        if missing:
            raise ValueError(
                f"Missing required environment variables: {', '.join(missing)}. "
                f"Please check your .env file."
            )


# Global config instance
config = Config()

