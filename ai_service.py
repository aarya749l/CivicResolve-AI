import streamlit as st
import os
import mimetypes

from pathlib import Path
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

# Load API key and model configuration
load_dotenv()

MODEL_NAME = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

API_KEY = (
    os.getenv("GEMINI_API_KEY")
    or os.getenv("GOOGLE_API_KEY")
)

if not API_KEY:
    try:
        API_KEY = (
            st.secrets.get("GEMINI_API_KEY")
            or st.secrets.get("GOOGLE_API_KEY")
        )
    except Exception:
        API_KEY = None

# Structured AI response
class ComplaintAnalysis(BaseModel):

    is_valid: bool

    category: str

    ai_summary: str

    priority_score: int = Field(
        ge=0,
        le=100
    )

    priority_level: str

    department: str

    reason: str

    image_observation: str

    action_plan: str

    confidence: float = Field(
        ge=0,
        le=1
    )

def analyze_complaint(
    description,
    location,
    image_path=None
):

    if not API_KEY:
        raise ValueError(
            "GEMINI_API_KEY is not set. Add it to your .env file "
            "or environment before running AI analysis."
        )

    client = genai.Client(
        api_key=API_KEY
    )

    prompt = f"""
    You are an AI civic complaint analysis system.

    Analyze the following citizen complaint.

    DESCRIPTION:
    {description}

    LOCATION:
    {location}

    Your tasks:

    1. Determine whether this is a genuine
       civic-related complaint.

    2. Identify the most suitable issue category.

    3. Write a short and clear summary.

    4. Estimate urgency using a score from
       0 to 100.

    5. Select priority level:
       Low, Medium, High or Critical.

    6. Recommend the appropriate municipal
       department.

    7. Explain the reason for your assessment.

    8. If an image is provided, describe
       what is visibly observable.

    9. Generate a practical action plan
       for the municipal department.

    10. Provide a confidence score between
        0 and 1.

    IMPORTANT:

    - Do not invent facts.
    - Do not assume an issue is verified
      just because a citizen reported it.
    - Distinguish observed image evidence
      from the citizen's description.
    - Use Critical only for apparent
      immediate serious safety risks.
    - If evidence is insufficient, say so.
    - Your recommendation is advisory,
      not an official municipal decision.
    """

    contents = [prompt]

    # Add image if available
    if image_path:

        path = Path(image_path)

        if path.exists():

            mime_type, _ = mimetypes.guess_type(
                str(path)
            )

            if mime_type and mime_type.startswith("image/"):

                image_bytes = path.read_bytes()

                image_part = types.Part.from_bytes(
                    data=image_bytes,
                    mime_type=mime_type
                )

                contents.append(image_part)

    # Send request to Gemini
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=contents,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ComplaintAnalysis,
            temperature=0.2
        )
    )

    # Extract structured response
    result = response.parsed

    if result is None:
        raise ValueError(
            "Gemini returned no structured analysis."
        )

    return result.model_dump()
