"""
Custom LangChain Agent Middleware for Budget Enforcement, Compliance, and Security.

This middleware provides:
- Token budget tracking and enforcement
- PII (Personally Identifiable Information) detection
- Rate limiting
- Hallucination detection via confidence scores
- Teams webhook alerts for security issues
- Compliance logging and disclaimers
"""
import logging
import re
import requests
import time
from datetime import datetime
from typing import TypedDict, Optional, Any, Dict, List, Tuple
from collections import defaultdict

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import BaseMessage, AIMessage

from config import config

# Configure logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL.upper(), logging.INFO),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Rate limiting storage (in-memory, use Redis for production)
_rate_limit_store: Dict[str, List[float]] = defaultdict(list)


# 1. Define Custom Agent State Schema (for Budget Tracking)
class CustomAgentState(TypedDict):
    """Custom fields to add to the agent's state."""
    token_budget_used: int
    user_id: str


# Helper Functions

def detect_pii(text: str) -> List[str]:
    """
    Detect PII patterns in text.
    Returns a list of detected PII types.
    """
    detected_pii = []
    
    # Email pattern
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    if re.search(email_pattern, text):
        detected_pii.append("EMAIL")
    
    # SSN pattern (XXX-XX-XXXX)
    ssn_pattern = r'\b\d{3}-\d{2}-\d{4}\b'
    if re.search(ssn_pattern, text):
        detected_pii.append("SSN")
    
    # Credit card pattern (16 digits, may have spaces or dashes)
    credit_card_pattern = r'\b(?:\d{4}[-\s]?){3}\d{4}\b'
    if re.search(credit_card_pattern, text):
        detected_pii.append("CREDIT_CARD")
    
    # Phone number patterns (various formats)
    phone_patterns = [
        r'\b\d{3}-\d{3}-\d{4}\b',  # XXX-XXX-XXXX
        r'\b\(\d{3}\)\s?\d{3}-\d{4}\b',  # (XXX) XXX-XXXX
        r'\b\d{10}\b',  # XXXXXXXXXX
        r'\b\+1\s?\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b',  # +1 XXX-XXX-XXXX
    ]
    for pattern in phone_patterns:
        if re.search(pattern, text):
            detected_pii.append("PHONE")
            break
    
    # IP address pattern (IPv4)
    ip_pattern = r'\b(?:\d{1,3}\.){3}\d{1,3}\b'
    if re.search(ip_pattern, text):
        detected_pii.append("IP_ADDRESS")
    
    return detected_pii


def check_rate_limit(user_id: str) -> Tuple[bool, int]:
    """
    Check if user has exceeded rate limit.
    Returns (is_allowed, current_count)
    """
    global _rate_limit_store
    current_time = time.time()
    window_seconds = config.WINDOW_MINUTES * 60
    
    # Clean old entries outside the time window
    user_requests = _rate_limit_store[user_id]
    user_requests[:] = [req_time for req_time in user_requests if current_time - req_time < window_seconds]
    
    # Check if limit exceeded
    current_count = len(user_requests)
    if current_count >= config.MAX_REQUESTS_PER_WINDOW:
        return (False, current_count)
    
    # Add current request
    user_requests.append(current_time)
    return (True, current_count + 1)


def detect_hallucination(message: BaseMessage) -> Tuple[bool, Optional[float]]:
    """
    Detect potential hallucination based on confidence scores.
    Returns (is_hallucination, confidence_score)
    """
    # Check if message has response_metadata with confidence score
    if hasattr(message, 'response_metadata') and message.response_metadata:
        confidence = message.response_metadata.get('confidence') or message.response_metadata.get('confidence_score')
        if confidence is not None:
            if confidence < config.HALLUCINATION_THRESHOLD:
                return (True, confidence)
            return (False, confidence)
    
    # Check if message has additional_kwargs with confidence
    if hasattr(message, 'additional_kwargs') and message.additional_kwargs:
        confidence = message.additional_kwargs.get('confidence') or message.additional_kwargs.get('confidence_score')
        if confidence is not None:
            if confidence < config.HALLUCINATION_THRESHOLD:
                return (True, confidence)
            return (False, confidence)
    
    # If no confidence score available, assume no hallucination
    return (False, None)


def send_teams_webhook(issues: List[str], user_id: str, details: str = "") -> bool:
    """
    Send alert to Teams webhook when issues are detected.
    Returns True if successful, False otherwise.
    """
    if not config.TEAMS_WEBHOOK_URL:
        logger.warning("TEAMS_WEBHOOK_URL not configured, skipping webhook notification")
        return False
    
    try:
        issue_text = ", ".join(issues)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        message = f"🚨 **AI Agent Alert**\n\n"
        message += f"**Detected Issues:** {issue_text}\n"
        message += f"**User ID:** {user_id}\n"
        message += f"**Timestamp:** {timestamp}\n"
        if details:
            message += f"**Details:** {details}\n"
        
        payload = {
            "text": message
        }
        
        response = requests.post(
            config.TEAMS_WEBHOOK_URL,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=5
        )
        
        if response.status_code == 200:
            logger.info(f"Teams webhook sent successfully for issues: {issue_text}")
            return True
        else:
            logger.warning(f"Teams webhook failed with status {response.status_code}")
            return False
    except Exception as e:
        logger.error(f"Error sending Teams webhook: {str(e)}", exc_info=True)
        return False


# 2. Define the Custom Middleware
class BudgetAndComplianceMiddleware(AgentMiddleware[Dict[str, Any], CustomAgentState]):
    """
    Middleware for budget enforcement, compliance logging, and security monitoring.
    - Tracks token usage.
    - Detects PII in input/output.
    - Enforces rate limiting.
    - Detects hallucinations via confidence scores.
    - Sends Teams webhook alerts when issues are detected.
    - Adds compliance logging via a system message.
    - Appends a disclaimer to the final response.
    """
    
    DEFAULT_STATE: CustomAgentState = {
        "token_budget_used": 0,
        "user_id": "ANONYMOUS",
    }
    
    # Map the custom state schema
    state_schema = CustomAgentState

    def __init__(self, max_tokens: Optional[int] = None):
        """
        Initialize the middleware.
        
        Args:
            max_tokens: Maximum token budget. If None, uses value from config.
        """
        super().__init__()
        self.MAX_TOKENS = max_tokens or config.MAX_TOKENS

    def before_agent(self, state: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """Hook to run before the agent starts. Used for budget check, rate limiting, and PII detection."""
        
        current_usage = state.get("token_budget_used", 0)
        user_id = state.get("user_id", self.DEFAULT_STATE["user_id"])
        issues = []
        details_parts = []
        
        # 🚫 BUDGET CHECK (Flow Control)
        if current_usage >= self.MAX_TOKENS:
            issues.append("TOKEN_BUDGET_EXCEEDED")
            details_parts.append(f"Token budget exceeded: {current_usage}/{self.MAX_TOKENS} tokens used")
            logger.warning(f"Budget of {self.MAX_TOKENS} tokens exceeded. TERMINATING.")
            
            final_message = AIMessage(
                content="Execution halted. The agent's token budget has been exhausted."
            )
            state["messages"] = [final_message]
            
            # Send webhook alert
            send_teams_webhook(issues, user_id, "; ".join(details_parts))
            return state

        # 🔒 RATE LIMITING CHECK
        is_allowed, request_count = check_rate_limit(user_id)
        if not is_allowed:
            issues.append("RATE_LIMIT")
            details_parts.append(f"Rate limit exceeded: {request_count}/{config.MAX_REQUESTS_PER_WINDOW} requests in {config.WINDOW_MINUTES} minute(s)")
            logger.warning(f"Rate limit exceeded for User ID: {user_id} ({request_count}/{config.MAX_REQUESTS_PER_WINDOW})")
            
            final_message = AIMessage(
                content=f"Request blocked: Rate limit exceeded. Maximum {config.MAX_REQUESTS_PER_WINDOW} requests per {config.WINDOW_MINUTES} minute(s)."
            )
            state["messages"] = [final_message]
            
            # Send webhook alert
            send_teams_webhook(issues, user_id, "; ".join(details_parts))
            return state

        # 🔍 PII DETECTION IN INPUT
        messages = state.get("messages", [])
        input_text = ""
        for msg in messages:
            if hasattr(msg, 'content') and isinstance(msg.content, str):
                input_text += msg.content + " "
        
        detected_pii = detect_pii(input_text)
        if detected_pii:
            issues.append("PII_DETECTED")
            details_parts.append(f"PII types found in input: {', '.join(detected_pii)}")
            logger.warning(f"PII detected in input for User ID: {user_id}: {', '.join(detected_pii)}")
            
            final_message = AIMessage(
                content="Request blocked: Sensitive information (PII) detected in input. Please remove personal information and try again."
            )
            state["messages"] = [final_message]
            
            # Send webhook alert
            send_teams_webhook(issues, user_id, "; ".join(details_parts))
            return state

        # 📄 CONTEXT INJECTION (Compliance Log)
        logger.info(f"Agent Run for User ID: {user_id}. Budget: {current_usage}/{self.MAX_TOKENS}")

        return state

    def after_model(self, state: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """Hook to run after the model call. Used for tracking token usage, hallucination detection, and PII detection."""
        
        # Get the latest message from the model
        last_message = state["messages"][-1]
        user_id = state.get("user_id", self.DEFAULT_STATE["user_id"])
        issues = []
        details_parts = []
        
        # 🧠 HALLUCINATION DETECTION
        is_hallucination, confidence_score = detect_hallucination(last_message)
        if is_hallucination:
            issues.append("HALLUCINATION")
            details_parts.append(f"Low confidence score detected: {confidence_score:.2f} (threshold: {config.HALLUCINATION_THRESHOLD})")
            logger.warning(f"Potential hallucination detected for User ID: {user_id}. Confidence: {confidence_score:.2f}")
            
            final_message = AIMessage(
                content="Response blocked: Low confidence score detected. The response may contain inaccurate information."
            )
            state["messages"][-1] = final_message
            
            # Send webhook alert
            send_teams_webhook(issues, user_id, "; ".join(details_parts))
            return state
        
        # 🔍 PII DETECTION IN OUTPUT
        output_text = ""
        if hasattr(last_message, 'content') and isinstance(last_message.content, str):
            output_text = last_message.content
        
        detected_pii = detect_pii(output_text)
        if detected_pii:
            issues.append("PII_DETECTED")
            details_parts.append(f"PII types found in output: {', '.join(detected_pii)}")
            logger.warning(f"PII detected in output for User ID: {user_id}: {', '.join(detected_pii)}")
            
            final_message = AIMessage(
                content="Response blocked: Sensitive information (PII) detected in output. Response has been filtered for security."
            )
            state["messages"][-1] = final_message
            
            # Send webhook alert
            send_teams_webhook(issues, user_id, "; ".join(details_parts))
            return state
        
        # 💵 MOCK TOKEN CALCULATION
        # In a real setup, you would use a callback to track actual token usage. 
        # Here we mock it by character count.
        consumed_tokens = len(output_text) // 4
        
        # Update the custom state
        new_usage = state.get("token_budget_used", 0) + consumed_tokens
        
        logger.debug(f"Model used ~{consumed_tokens} tokens. Total used: {new_usage}")
        
        state["token_budget_used"] = new_usage
        return state

    def after_agent(self, state: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """Hook to run after the entire agent run finishes. Used for final modification."""
        
        # Get the final AI response (last message)
        final_message = state["messages"][-1]
        
        # 📝 OUTPUT DISCLAIMER
        if hasattr(final_message, 'content') and isinstance(final_message.content, str):
            final_message.content += f"\n\n***(Disclaimer: This response was generated by an AI agent for User: {state.get('user_id')})***"
        
        # Replace the last message with the modified one
        state["messages"][-1] = final_message
        return state
