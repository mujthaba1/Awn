
import json
import urllib.request
import urllib.error

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen3:4b"


def analyze_incident_context(clip_analysis):

    incident_context = clip_analysis.get("incident_context", {})

    image_findings = {
        "waste_detected": clip_analysis.get("is_waste_detected"),
        "suggested_category": clip_analysis.get("detected_category"),
        "image_observations": clip_analysis.get("observations")
    }

    prompt = f"""
/no_think

You are an environmental assessment assistant
for the Awn environmental reporting platform in Al Dhafra.

Prepare a preliminary environmental assessment for a
Response Officer.

INCIDENT INFORMATION:
{json.dumps(incident_context, indent=2)}

IMAGE CLASSIFICATION FINDINGS:
{json.dumps(image_findings, indent=2)}

IMPORTANT GUIDELINES:

1. The image classification is an automated suggestion,
   not a confirmed identification.
2. You have not independently inspected the photograph.
3. Distinguish reporter-provided information from
   automated image classification.
4. Do not invent details.
5. Do not claim toxicity, pollution, contamination,
   wildlife harm or health hazards without evidence.
6. Do not assign a final environmental risk rating.
7. Use clear, professional, human-readable language.
8. Do not include confidence scores, percentages,
   numerical weights or technical model information.
9. If information is unavailable, explicitly say so.
10. Recommend physical inspection where appropriate.

Return ONLY a valid JSON object with exactly these
four string fields:

{{
  "observations": "A concise summary of the reported incident and available image classification findings.",
  "potential_concerns": "Environmental concerns that may warrant investigation, without presenting assumptions as facts.",
  "missing_information": "Important information that a Response Officer should verify.",
  "recommended_actions": "Practical next steps for the Response Officer."
}}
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
