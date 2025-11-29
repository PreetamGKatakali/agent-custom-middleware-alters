"""
Example usage of the BudgetAndComplianceMiddleware.

This file contains example invocations demonstrating various middleware features.
Run this file to see the middleware in action.
"""
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage

from index import BudgetAndComplianceMiddleware
from config import config

# Validate configuration
try:
    config.validate()
except ValueError as e:
    print(f"Configuration error: {e}")
    exit(1)

# Instantiate the custom middleware
custom_middleware = BudgetAndComplianceMiddleware()

# Initialize the agent
agent = create_agent(
    model=ChatOpenAI(
        model=config.LITELLM_MODEL,
        temperature=0,
        base_url=config.LITELLM_BASE_URL,
        api_key=config.LITELLM_API_KEY
    ),
    tools=[],  # Add your tools here
    middleware=[custom_middleware],  # Inject the custom middleware
)

# --- Example Invocations ---

if __name__ == "__main__":
    # Example 1: Normal request (should pass)
    print("=" * 60)
    print("Example 1: Normal Request (Should Pass)")
    print("=" * 60)
    try:
        result1 = agent.invoke(
            {
                "messages": [HumanMessage(content="Hello, please provide a brief summary of the LangChain framework.")],
                "user_id": "Alice-4567"
            }
        )
        print("\n--- Final Agent Response ---")
        print(result1["messages"][-1].content)
        print("\n--- Final State ---")
        print(f"Final Tokens Used: {result1['token_budget_used']}")
        print(f"Final User ID: {result1['user_id']}")
    except Exception as e:
        print(f"Error in Example 1: {e}")

    # Example 2: Token Budget Exceeded (should be blocked)
    print("\n" + "=" * 60)
    print("Example 2: Token Budget Exceeded (Should Be Blocked)")
    print("=" * 60)
    print(f"MAX_TOKENS limit: {custom_middleware.MAX_TOKENS}")
    print("Simulating a request where token budget is already exceeded...")
    print("Note: In a real scenario, tokens accumulate over multiple requests.")
    print("Here we simulate by setting token_budget_used to the limit.\n")

    try:
        # Simulate that the user has already used tokens at the limit
        result2 = agent.invoke(
            {
                "messages": [HumanMessage(content="This is a test message that should be blocked due to token budget.")],
                "user_id": "TokenTest-User",
                "token_budget_used": custom_middleware.MAX_TOKENS  # Set to max to trigger the limit
            }
        )
        print("\n--- Final Agent Response ---")
        print(result2["messages"][-1].content)
        print("\n--- Final State ---")
        print(f"Final Tokens Used: {result2.get('token_budget_used', 'N/A')}")
        print(f"Final User ID: {result2.get('user_id', 'N/A')}")
        print("\n💡 Note: A Teams webhook alert should have been sent for TOKEN_BUDGET_EXCEEDED")
    except Exception as e:
        print(f"Error in Example 2: {e}")

    # Example 3: PII Detection - Email in input (should be blocked)
    print("\n" + "=" * 60)
    print("Example 3: PII Detection - Email in Input (Should Be Blocked)")
    print("=" * 60)
    try:
        result3 = agent.invoke(
            {
                "messages": [HumanMessage(content="My email is john.doe@example.com. Can you help me?")],
                "user_id": "Bob-7890"
            }
        )
        print("\n--- Final Agent Response ---")
        print(result3["messages"][-1].content)
        print("\n--- Final State ---")
        print(f"Final Tokens Used: {result3['token_budget_used']}")
        print(f"Final User ID: {result3['user_id']}")
    except Exception as e:
        print(f"Error in Example 3: {e}")

