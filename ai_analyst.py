import os
import json

from dotenv import load_dotenv
from google import genai

from data_tools import generate_business_summary


# ============================================================
# 1. LOAD GEMINI
# ============================================================

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")


if not api_key:
    client = None
else:
    client = genai.Client(
        api_key=api_key
    )


# ============================================================
# 2. GENERATE BUSINESS ANALYSIS
# ============================================================

def generate_ai_analysis(
    question,
    file_path
):

    if client is None:

        return {
            "success": False,
            "answer":
                "Gemini API key is not configured."
        }


    # --------------------------------------------------------
    # Generate factual dataset summary with Pandas
    # --------------------------------------------------------

    summary = generate_business_summary(
        file_path
    )


    # --------------------------------------------------------
    # Convert summary to JSON
    # --------------------------------------------------------

    summary_json = json.dumps(
        summary,
        indent=2,
        default=str
    )


    # --------------------------------------------------------
    # AI prompt
    # --------------------------------------------------------

    prompt = f"""
You are a professional business data analyst.

Analyze the user's question using ONLY the
dataset information provided below.

Do not invent numbers.

If the data does not support a conclusion,
clearly say so.

Provide practical recommendations for management.

User question:
{question}

Dataset analysis:
{summary_json}

Give a concise but useful business analysis.

When appropriate, structure the response with:

1. Key Finding
2. Why It Matters
3. Recommended Strategy
4. Expected Business Impact
"""


    # --------------------------------------------------------
    # Gemini request
    # --------------------------------------------------------

    try:

        interaction = client.interactions.create(

            model="gemini-3.6-flash",

            input=prompt

        )


        answer = interaction.output_text


        return {

            "success": True,

            "answer": answer

        }


    except Exception as e:

        error_message = str(e)


        if "429" in error_message:

            return {

                "success": False,

                "quota_exceeded": True,

                "answer":
                    "Gemini API quota exceeded. "
                    "The local Pandas analysis is still available."

            }


        return {

            "success": False,

            "answer":
                f"Gemini analysis failed: {error_message}"

        }