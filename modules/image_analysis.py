
from pathlib import Path

from PIL import Image
from transformers import pipeline


# --------------------------------------------------
# Model configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_DIR = (
    BASE_DIR
    / "models"
    / "clip-vit-base-patch32"
)

MODEL_NAME = "openai/clip-vit-base-patch32"

_classifier = None


# --------------------------------------------------
# Classification labels
# --------------------------------------------------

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


# --------------------------------------------------
# Load CLIP model
# --------------------------------------------------

def get_classifier():

    global _classifier

    if _classifier is None:

        if not MODEL_DIR.exists():
            raise FileNotFoundError(
                f"CLIP model not found: {MODEL_DIR}"
            )

        _classifier = pipeline(
            task="zero-shot-image-classification",
            model=str(MODEL_DIR),
            local_files_only=True
        )

    return _classifier


# --------------------------------------------------
# Analyse incident image
# --------------------------------------------------

def analyze_incident_image(image_path, incident_details=None):

    try:

        image_path = Path(image_path)

        if not image_path.is_file():
            raise FileNotFoundError(
                f"Incident image not found: {image_path}"
            )

        image = Image.open(image_path).convert("RGB")

        incident_details = incident_details or {}

        incident_context = {
            "reported_category": incident_details.get("category"),
            "reported_description": incident_details.get("description"),
            "area": incident_details.get("area"),
            "location_description": incident_details.get(
                "location_description"
            ),
            "landmark": incident_details.get("landmark"),
            "waste_type": incident_details.get("waste_type"),
            "estimated_quantity": incident_details.get(
                "estimated_quantity"
            ),
            "quantity_unit": incident_details.get("quantity_unit"),
            "affected_area": incident_details.get("affected_area"),
            "affected_area_unit": incident_details.get(
                "affected_area_unit"
            )
        }

        classifier = get_classifier()

        results = classifier(
            image,
            candidate_labels=CANDIDATE_LABELS
        )

        # Highest similarity match
        top_result = results[0]

        # Capture the three highest-scoring matches.
        top_matches = results[:3]

        top_matches_text = "; ".join(
            f'{item["label"]} ({float(item["score"]):.3f})'
            for item in top_matches
        )

        # Capture the three highest-scoring matches.
        top_matches = results[:3]

        top_matches_text = "; ".join(
            f'{item["label"]} ({float(item["score"]):.3f})'
            for item in top_matches
        )

        detected_label = top_result["label"]
        similarity_score = float(top_result["score"])

        is_waste_detected = (
            detected_label not in NON_WASTE_LABELS
        )

        if not is_waste_detected:

            return {
                "is_waste_detected": False,
                "detected_category": "No visible waste detected",
                "suggested_risk": "Not assessed",
                "confidence": similarity_score,
                "observations": (
                    "The image does not clearly match "
                    "any of the supported waste categories. "
                    f"Top CLIP matches: {top_matches_text}."
                ),
                "recommended_action": (
                    "Request a clearer photograph showing "
                    "the reported environmental issue."
                ),
                "requires_human_review": True,
                "incident_context": incident_context,
                "model_name": MODEL_NAME
            }

        detected_category = WASTE_CATEGORY_MAP.get(
            detected_label,
            "Other / Unknown"
        )

        observations = (
            f"The image most closely matches "
            f"{detected_category.lower()}. "
            f"CLIP similarity score: "
            f"{similarity_score:.3f}. "
            f"Top matches: {top_matches_text}."
        )

        return {
            "is_waste_detected": True,
            "detected_category": detected_category,
            "suggested_risk": "Not assessed",
            "confidence": similarity_score,
            "observations": observations,
            "recommended_action": (
                "Refer the incident to a Response Officer "
                "for physical verification and assessment."
            ),
            "requires_human_review": True,
            "incident_context": incident_context,
            "model_name": MODEL_NAME
        }

    except Exception as error:

        return {
            "is_waste_detected": None,
            "detected_category": "Analysis unavailable",
            "suggested_risk": "Not assessed",
            "confidence": None,
            "observations": str(error),
            "recommended_action": "Manual review required.",
            "requires_human_review": True,
            "model_name": MODEL_NAME
        }
