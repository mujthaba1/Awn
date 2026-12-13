from transformers import pipeline
from PIL import Image
from pathlib import Path

# Load the pretrained vision model.
# The model is downloaded automatically on first use.
BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_DIR = BASE_DIR / "models" / "clip-vit-base-patch32"

_classifier = None

def get_classifier():

    global _classifier

    if _classifier is None:

        if not MODEL_DIR.exists() or not any(MODEL_DIR.iterdir()):
            raise FileNotFoundError(
                f"CLIP model not found at: {MODEL_DIR}. "
                "Run scripts/download_model.py first."
            )

        _classifier = pipeline(
            task="zero-shot-image-classification",
            model=str(MODEL_DIR)
        )

    return _classifier

# Candidate descriptions for image classification.
CANDIDATE_LABELS = [
    "plastic waste and plastic litter",
    "glass bottles and broken glass litter",
    "metal waste and scrap metal",
    "paper and cardboard waste",
    "food waste and organic litter",
    "construction debris and rubble",
    "electronic waste and discarded electronics",
    "hazardous waste and chemical containers",
    "mixed garbage and dumped rubbish",
    "a clean outdoor environment without litter",
    "an animal or wildlife",
    "a person or portrait",
    "a vehicle or machinery",
    "an indoor scene without visible waste"
]

WASTE_CATEGORY_MAP = {
    "plastic waste and plastic litter": "Plastic",
    "glass bottles and broken glass litter": "Glass",
    "metal waste and scrap metal": "Metal",
    "paper and cardboard waste": "Paper / Cardboard",
    "food waste and organic litter": "Food / Organic",
    "construction debris and rubble": "Construction Debris",
    "electronic waste and discarded electronics": "Electronic Waste",
    "hazardous waste and chemical containers": "Potentially Hazardous Waste",
    "mixed garbage and dumped rubbish": "Mixed Waste"
}

NON_WASTE_LABELS = {
    "a clean outdoor environment without litter",
    "an animal or wildlife",
    "a person or portrait",
    "a vehicle or machinery",
    "an indoor scene without visible waste"
}


def analyze_incident_image(image_path):

    try:
        image = Image.open(image_path).convert("RGB")

        classifier = get_classifier()

        results = classifier(
            image,
            candidate_labels=CANDIDATE_LABELS
        )

        top_result = results[0]

        detected_label = top_result["label"]
        confidence = float(top_result["score"])

        is_waste = detected_label not in NON_WASTE_LABELS

        if not is_waste:
            return {
                "detected_category": "No visible waste detected",
                "suggested_risk": "Low",
                "confidence": confidence,
                "observations": (
                    "The image does not clearly show "
                    "environmental litter or dumped waste."
                ),
                "recommended_action": (
                    "Request a clearer photograph showing "
                    "the reported environmental issue."
                ),
                "requires_human_review": True
            }

        detected_category = WASTE_CATEGORY_MAP.get(
            detected_label,
            "Other / Unknown"
        )

        # Risk is a preliminary recommendation,
        # not a definitive environmental assessment.
        if detected_category == "Potentially Hazardous Waste":
            suggested_risk = "High"

        elif detected_category == "Construction Debris":
            suggested_risk = "Medium"

        else:
            suggested_risk = "Low"

        requires_human_review = (
            confidence < 0.35
            or detected_category == "Potentially Hazardous Waste"
        )

        observations = (
            f"AI identified possible {detected_category.lower()}. "
            f"Classification confidence: {confidence:.1%}."
        )

        recommended_action = (
            "Refer the incident to a Response Officer "
            "for physical verification and appropriate action."
        )

        return {
            "detected_category": detected_category,
            "suggested_risk": suggested_risk,
            "confidence": confidence,
            "observations": observations,
            "recommended_action": recommended_action,
            "requires_human_review": requires_human_review
        }

    except Exception as error:

        return {
            "detected_category": "Analysis unavailable",
            "suggested_risk": "Not assessed",
            "confidence": 0.0,
            "observations": str(error),
            "recommended_action": (
                "Manual review required."
            ),
            "requires_human_review": True
        }
