
import json
import urllib.request

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen3:4b"


def analyze_incident_context(clip_analysis):

    incident_context = clip_analysis.get("incident_context", {})

    image_findings = {
        "environmental_incident_detected": (
            clip_analysis.get("is_waste_detected")
        ),
        "incident_type": clip_analysis.get("incident_type"),
        "suggested_category": clip_analysis.get("detected_category"),
        "preliminary_observations": clip_analysis.get("observations"),
        "requires_human_review": (
            clip_analysis.get("requires_human_review", True)
        )
    }

    prompt = f"""
/no_think

You are an environmental assessment assistant
for the Awn environmental reporting platform
in Al Dhafra, Abu Dhabi.

Prepare a preliminary environmental assessment
for a Response Officer.

INCIDENT INFORMATION PROVIDED BY THE REPORTER:
{json.dumps(incident_context, indent=2)}

AUTOMATED IMAGE CLASSIFICATION FINDINGS:
{json.dumps(image_findings, indent=2)}

ASSESSMENT INSTRUCTIONS:

GENERAL:
1. This is a preliminary assessment, not a final decision.
2. You have not independently viewed the photograph.
3. Treat image classification as a suggestion, not confirmed fact.
4. Clearly distinguish reported information from AI findings.
5. Do not invent observations or missing details.
6. Do not claim toxicity, contamination, pollution,
   wildlife harm or health hazards without evidence.
7. Do not assign a final environmental risk rating.
8. Use professional, clear, human-readable language.
9. Do not include model names, similarity scores,
   percentages, numerical weights or technical terminology.

INCIDENT TYPES:

SOLID WASTE:
Consider waste accumulation, possible sharp objects,
improper disposal and the need to identify waste materials.

FIRE AND SMOKE:
Consider whether the fire may still be active,
smoke exposure, nearby vegetation and potential fire spread.
Recommend keeping people away and notifying the appropriate
emergency or response authority if an active fire is reported.
Never assume the fire is extinguished.

OIL AND FUEL SPILLS:
Consider the affected surface, possible movement towards
soil, drainage systems or water, and the need to identify
the substance and approximate affected area.
Recommend preventing contact and notifying the appropriate
response team. Do not recommend untrained cleanup.

CHEMICAL SPILLS:
Consider unknown substances, leaking containers,
potential exposure and the need for specialist handling.
Recommend avoiding contact and arranging qualified inspection.

WATER POLLUTION:
Consider the affected water body, visible discharge,
discolouration and possible sources.
Do not claim contamination without verification.

OTHER ENVIRONMENTAL INCIDENTS:
Describe the available information and recommend
appropriate physical inspection.

OUTPUT REQUIREMENTS:

Return ONLY a valid JSON object with exactly
these four string fields:

{{
    "observations": "Summarise the reported incident and tentative image classification.",
    "potential_concerns": "Describe possible environmental concerns requiring verification.",
    "missing_information": "Identify the information required for proper assessment.",
    "recommended_actions": "Provide practical and appropriate next steps for the Response Officer."
}}

Each field must contain meaningful, concise text.
Do not repeat the same information unnecessarily.
If evidence is insufficient, explicitly state that.
"""

    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "format": {
            "type": "object",
            "properties": {
                "observations": {"type": "string"},
                "potential_concerns": {"type": "string"},
                "missing_information": {"type": "string"},
                "recommended_actions": {"type": "string"}
            },
            "required": [
                "observations",
                "potential_concerns",
                "missing_information",
                "recommended_actions"
            ],
            "additionalProperties": False
        },
        "think": False,
        "options": {
            "temperature": 0.2,
            "num_predict": 500
        }
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=300
        ) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

        analysis = json.loads(result["response"])

        required_fields = [
            "observations",
            "potential_concerns",
            "missing_information",
            "recommended_actions"
        ]

        for field in required_fields:

            if not isinstance(analysis.get(field), str):
                raise ValueError(
                    f"Invalid or missing assessment field: {field}"
                )

            if not analysis[field].strip():
                raise ValueError(
                    f"Empty assessment field: {field}"
                )

        return {
            "status": "Completed",
            "model_name": MODEL_NAME,
            "analysis": analysis
        }

    except Exception as error:

        return {
            "status": "Failed",
            "model_name": MODEL_NAME,
            "error": str(error),
            "analysis": None
        }
