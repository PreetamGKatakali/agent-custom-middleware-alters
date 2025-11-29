# Custom LangChain Agent Middleware

A production-ready custom middleware for LangChain agents that provides budget enforcement, compliance logging, and security monitoring.

## Features

- **Token Budget Tracking**: Enforces token usage limits per user/session
- **PII Detection**: Automatically detects and blocks Personally Identifiable Information (PII) in both input and output
- **Rate Limiting**: Prevents abuse by limiting requests per time window
- **Hallucination Detection**: Monitors confidence scores to detect potentially inaccurate responses
- **Teams Webhook Alerts**: Sends real-time alerts to Microsoft Teams when security issues are detected
- **Compliance Logging**: Adds disclaimers and logs all agent interactions

## Installation

1. Clone the repository:
```bash
git clone <your-repo-url>
cd custom-middleware-langchain
```

2. Create a virtual environment (recommended):
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Set up environment variables:
   
   Create a `.env` file in the project root with the following content:
   
```bash
# Create .env file
cat > .env << 'EOF'
# LiteLLM Configuration
LITELLM_API_KEY=your_litellm_api_key_here
LITELLM_BASE_URL=https://litellm-dev.sangria.tech/
LITELLM_MODEL=sangria_reasoning_claude

# Teams Webhook Configuration
TEAMS_WEBHOOK_URL=your_teams_webhook_url_here

# Middleware Configuration
HALLUCINATION_THRESHOLD=0.7
MAX_REQUESTS_PER_WINDOW=2
WINDOW_MINUTES=1
MAX_TOKENS=10

# Logging Configuration
LOG_LEVEL=INFO
EOF
```

   Or manually create `.env` file with your configuration:
```env
# LiteLLM Configuration
LITELLM_API_KEY=your_litellm_api_key_here
LITELLM_BASE_URL=https://litellm-dev.sangria.tech/
LITELLM_MODEL=sangria_reasoning_claude

# Teams Webhook Configuration
TEAMS_WEBHOOK_URL=your_teams_webhook_url_here

# Middleware Configuration
HALLUCINATION_THRESHOLD=0.7
MAX_REQUESTS_PER_WINDOW=2
WINDOW_MINUTES=1
MAX_TOKENS=10

# Logging Configuration
LOG_LEVEL=INFO
```

## Usage

### Basic Usage

```python
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from index import BudgetAndComplianceMiddleware
from config import config

# Validate configuration
config.validate()

# Create middleware instance
middleware = BudgetAndComplianceMiddleware()

# Create agent with middleware
agent = create_agent(
    model=ChatOpenAI(
        model=config.LITELLM_MODEL,
        temperature=0,
        base_url=config.LITELLM_BASE_URL,
        api_key=config.LITELLM_API_KEY
    ),
    tools=[],  # Add your tools here
    middleware=[middleware],
)

# Invoke agent
result = agent.invoke({
    "messages": [HumanMessage(content="Hello, how can you help me?")],
    "user_id": "user-123"
})

print(result["messages"][-1].content)
```

### Running Examples

Run the example file to see the middleware in action:

```bash
python main.py
```

## Configuration

All configuration is managed through environment variables in the `.env` file:

| Variable | Description | Default |
|----------|-------------|---------|
| `LITELLM_API_KEY` | Your LiteLLM API key | Required |
| `LITELLM_BASE_URL` | LiteLLM base URL | `https://litellm-dev.sangria.tech/` |
| `LITELLM_MODEL` | Model name to use | `sangria_reasoning_claude` |
| `TEAMS_WEBHOOK_URL` | Microsoft Teams webhook URL for alerts | Required |
| `HALLUCINATION_THRESHOLD` | Confidence score threshold (0-1) | `0.7` |
| `MAX_REQUESTS_PER_WINDOW` | Maximum requests per time window | `2` |
| `WINDOW_MINUTES` | Time window in minutes | `1` |
| `MAX_TOKENS` | Maximum token budget | `10` |
| `LOG_LEVEL` | Logging level (DEBUG, INFO, WARNING, ERROR) | `INFO` |

## PII Detection

The middleware detects the following PII types:
- Email addresses
- Social Security Numbers (SSN)
- Credit card numbers
- Phone numbers (various formats)
- IP addresses (IPv4)

## Rate Limiting

Rate limiting is currently implemented using in-memory storage. For production deployments with multiple instances, consider using Redis or another distributed cache.

## Security Notes

- **Never commit `.env` file**: The `.env` file is already in `.gitignore`
- **API Keys**: Keep your API keys secure and rotate them regularly
- **Webhook URLs**: Teams webhook URLs contain sensitive information - keep them secure
- **PII Detection**: The PII detection uses regex patterns and may have false positives/negatives. Adjust patterns as needed for your use case.

## Project Structure

```
custom-middleware-langchain/
├── index.py              # Main middleware implementation
├── config.py             # Configuration management
├── main.py               # Example usage and demonstrations
├── requirements.txt      # Python dependencies
├── .env                  # Your environment variables (not in git - create this)
├── .gitignore           # Git ignore rules
└── README.md            # This file
```

## Development

### Adding Custom Tools

To add custom tools to your agent:

```python
from langchain.tools import Tool

def my_custom_function(query: str) -> str:
    """Custom function description."""
    return "Result"

my_tool = Tool(
    name="MyTool",
    func=my_custom_function,
    description="Description of what the tool does"
)

agent = create_agent(
    model=...,
    tools=[my_tool],  # Add your tools here
    middleware=[middleware],
)
```

### Customizing Middleware

You can customize the middleware by passing parameters:

```python
# Custom token budget
middleware = BudgetAndComplianceMiddleware(max_tokens=100)
```

## Production Considerations

1. **Rate Limiting**: Replace in-memory rate limiting with Redis for distributed systems
2. **Token Tracking**: Implement proper token counting using LangChain callbacks instead of character-based estimation
3. **Logging**: Set up proper log aggregation (e.g., ELK stack, CloudWatch)
4. **Monitoring**: Add metrics collection (e.g., Prometheus, Datadog)
5. **Error Handling**: Implement retry logic and circuit breakers for external services
6. **Testing**: Add unit tests and integration tests

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]

