import streamlit as st
import os
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

from dotenv import load_dotenv
from google import genai
from google.genai import types
from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field

# Find the main CivicResolve project folder
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Load .env from the main project folder
ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(ENV_FILE)

MODEL_NAME = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)


@lru_cache(maxsize=1)
def _get_gemini_client() -> genai.Client:

    api_key = (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
    )

    if not api_key:
        try:
            api_key = (
                st.secrets.get("GEMINI_API_KEY")
                or st.secrets.get("GOOGLE_API_KEY")
            )
        except Exception:
            api_key = None

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. "
            "Please configure it in Streamlit Secrets."
        )

    return genai.Client(api_key=api_key)



# ------------------------------------------------
# SHARED STATE
# ------------------------------------------------

class CivicState(TypedDict, total=False):

    complaint_id: str
    description: str
    location: str
    image_path: str

    is_valid: bool
    verification_reason: str

    category: str
    ai_summary: str
    image_observation: str

    priority_score: int
    priority_level: str
    priority_reason: str

    department: str
    department_reason: str

    action_plan: str
    confidence: float

    agent_logs: list

# ------------------------------------------------
# STRUCTURED OUTPUT MODELS
# ------------------------------------------------

class VerificationResult(BaseModel):

    is_valid: bool

    reason: str

class ClassificationResult(BaseModel):

    category: str

    summary: str

    image_observation: str

class ActionPlanResult(BaseModel):

    action_plan: str

    confidence: float = Field(
        ge=0,
        le=1
    )

# ------------------------------------------------
# GEMINI HELPER
# ------------------------------------------------

def call_gemini(prompt, schema, image_path=None):

    contents = [prompt]

    if image_path:

        path = Path(image_path)

        if path.exists():

            mime_type = "image/jpeg"

            if path.suffix.lower() == ".png":
                mime_type = "image/png"

            elif path.suffix.lower() == ".webp":
                mime_type = "image/webp"

            image_part = types.Part.from_bytes(
                data=path.read_bytes(),
                mime_type=mime_type
            )

            contents.append(image_part)

    response = _get_gemini_client().models.generate_content(
        model=MODEL_NAME,
        contents=contents,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0.2
        )
    )

    if response.parsed is None:
        raise ValueError(
            "Gemini returned an empty structured response."
        )

    return response.parsed.model_dump()

# ------------------------------------------------
# AGENT 1: VERIFICATION
# ------------------------------------------------

def verification_agent(state):

    prompt = f"""
    You are the CivicResolve Verification Agent.

    Check whether this report describes a genuine
    civic or public infrastructure issue.

    Description:
    {state['description']}

    Location:
    {state['location']}

    Mark invalid only if it is clearly unrelated,
    abusive, spam, or impossible to process.

    Do not reject a genuine complaint merely because
    some details are missing.

    Return the result using the required schema.
    """

    result = call_gemini(
        prompt,
        VerificationResult
    )

    logs = state.get("agent_logs", [])

    logs.append({
        "agent": "Verification Agent",
        "status": "Completed",
        "output": result["reason"]
    })

    return {
        "is_valid": result["is_valid"],
        "verification_reason": result["reason"],
        "agent_logs": logs
    }

# ------------------------------------------------
# AGENT 2: CLASSIFICATION
# ------------------------------------------------

def classification_agent(state):

    prompt = f"""
    You are the CivicResolve Classification Agent.

    Classify this civic complaint.

    Description:
    {state['description']}

    Location:
    {state['location']}

    Choose a suitable civic category.

    Write a concise summary.

    If an image is provided, describe only
    visible evidence. Do not invent details.

    If there is no image, write:
    No image provided.

    Return the result using the required schema.
    """

    result = call_gemini(
        prompt,
        ClassificationResult,
        state.get("image_path")
    )

    logs = state.get("agent_logs", [])

    logs.append({
        "agent": "Classification Agent",
        "status": "Completed",
        "output": result["category"]
    })

    return {
        "category": result["category"],
        "ai_summary": result["summary"],
        "image_observation": result["image_observation"],
        "agent_logs": logs
    }

# ------------------------------------------------
# AGENT 3: PRIORITY
# ------------------------------------------------

def priority_agent(state):

    description = state["description"].lower()

    critical_words = [
        "collapse",
        "electrocution",
        "fire",
        "explosion",
        "life threatening",
        "severe flooding"
    ]

    high_words = [
        "accident",
        "danger",
        "hazard",
        "deep pothole",
        "exposed wire",
        "overflow"
    ]

    medium_words = [
        "broken",
        "damaged",
        "leak",
        "blocked"
    ]

    if any(word in description for word in critical_words):

        score = 95
        level = "Critical"
        reason = (
            "Description contains indicators "
            "of a potentially serious safety risk."
        )

    elif any(word in description for word in high_words):

        score = 80
        level = "High"
        reason = (
            "Description contains indicators "
            "of a significant safety or service issue."
        )

    elif any(word in description for word in medium_words):

        score = 60
        level = "Medium"
        reason = (
            "Description indicates a service "
            "or infrastructure problem."
        )

    else:

        score = 35
        level = "Low"
        reason = (
            "No explicit high-risk indicators "
            "were identified in the description."
        )

    logs = state.get("agent_logs", [])

    logs.append({
        "agent": "Priority Agent",
        "status": "Completed",
        "output": f"{level} - {score}/100"
    })

    return {
        "priority_score": score,
        "priority_level": level,
        "priority_reason": reason,
        "agent_logs": logs
    }

# ------------------------------------------------
# AGENT 4: DEPARTMENT ROUTING
# ------------------------------------------------

def department_agent(state):

    category = state.get(
        "category",
        ""
    ).lower()

    routing_rules = {

        "road": "Roads and Traffic Department",
        "pothole": "Roads and Traffic Department",
        "infrastructure": "Roads and Traffic Department",

        "garbage": "Waste Management Department",
        "waste": "Waste Management Department",
        "sanitation": "Waste Management Department",

        "water": "Water Supply Department",
        "leak": "Water Supply Department",

        "streetlight": "Electrical Maintenance Department",
        "electric": "Electrical Maintenance Department",

        "drainage": "Drainage Department",
        "sewer": "Drainage Department"
    }

    department = "General Civic Administration"

    for keyword, value in routing_rules.items():

        if keyword in category:

            department = value
            break

    reason = (
        f"The category '{state.get('category')}' "
        f"matches the routing rules for {department}."
    )

    logs = state.get("agent_logs", [])

    logs.append({
        "agent": "Department Agent",
        "status": "Completed",
        "output": department
    })

    return {
        "department": department,
        "department_reason": reason,
        "agent_logs": logs
    }

# ------------------------------------------------
# AGENT 5: ACTION PLAN
# ------------------------------------------------

def action_plan_agent(state):

    prompt = f"""
    You are the CivicResolve Action Plan Agent.

    Create a practical proposed action plan.

    Complaint:
    {state['description']}

    Category:
    {state['category']}

    Priority:
    {state['priority_level']}

    Department:
    {state['department']}

    Image observation:
    {state.get('image_observation', '')}

    Provide 3 to 5 clear steps.

    Do not claim that work has already been performed.

    The plan is a recommendation for human review.

    Return the result using the required schema.
    """

    result = call_gemini(
        prompt,
        ActionPlanResult
    )

    logs = state.get("agent_logs", [])

    logs.append({
        "agent": "Action Plan Agent",
        "status": "Completed",
        "output": "Action plan generated"
    })

    return {
        "action_plan": result["action_plan"],
        "confidence": result["confidence"],
        "agent_logs": logs
    }

# ------------------------------------------------
# COORDINATOR
# ------------------------------------------------

def route_after_verification(state):

    if state.get("is_valid"):
        return "classification"

    return END

def build_workflow():

    graph = StateGraph(CivicState)

    graph.add_node(
        "verification",
        verification_agent
    )

    graph.add_node(
        "classification",
        classification_agent
    )

    graph.add_node(
        "priority",
        priority_agent
    )

    graph.add_node(
        "department",
        department_agent
    )

    graph.add_node(
        "action_plan",
        action_plan_agent
    )

    graph.set_entry_point("verification")

    graph.add_conditional_edges(
        "verification",
        route_after_verification,
        {
            "classification": "classification",
            END: END
        }
    )

    graph.add_edge(
        "classification",
        "priority"
    )

    graph.add_edge(
        "priority",
        "department"
    )

    graph.add_edge(
        "department",
        "action_plan"
    )

    graph.add_edge(
        "action_plan",
        END
    )

    return graph.compile()

# ------------------------------------------------
# RUN MULTI-AGENT SYSTEM
# ------------------------------------------------

def run_multi_agent_workflow(
    complaint_id,
    description,
    location,
    image_path=None
):

    workflow = build_workflow()

    initial_state = {
        "complaint_id": complaint_id,
        "description": description,
        "location": location,
        "image_path": image_path,
        "agent_logs": []
    }

    result = workflow.invoke(initial_state)

    return result
