
from pathlib import Path

from PIL import Image
from transformers import pipeline


# --------------------------------------------------
# Model configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_DIR = BASE_DIR / "models" / "clip-vit-base-patch32"

MODEL_NAME = "openai/clip-vit-base-patch32"

_classifier = None


# --------------------------------------------------
# Environmental incident classification labels
# --------------------------------------------------

CANDIDATE_LABELS = [
    # Solid waste
    "plastic waste and plastic litter dumped outdoors",
    "glass bottles and broken glass scattered outdoors",
    "metal scrap and discarded metal objects",
    "paper and cardboard waste dumped outdoors",
    "food waste and organic rubbish",
    "construction debris and rubble dumped outdoors",
    "discarded electronic equipment and electronic waste",
    "mixed household garbage and rubbish dumped outdoors",
    "hazardous waste and chemical waste containers",

    # Desert and campsite litter
    "plastic bags and bottles scattered across desert sand",
    "rubbish and discarded packaging scattered around a desert campsite",
    "litter dumped on open desert ground",
    "food wrappers and plastic containers scattered on sand",
    "a pile of mixed rubbish in a desert landscape",
    "scattered human waste and litter in a natural outdoor area",

    # Fire and smoke
    "an active fire burning grass or dry vegetation",
    "an active wildfire or desert vegetation fire",
    "a fire burning a pile of dumped rubbish",
    "a fire burning waste materials",
    "smoke rising from a fire",
    "burnt vegetation and fire damage after a fire",
    "a controlled campfire with visible flames",

    # Oil and fuel spills
    "an oil spill on the ground or desert soil",
    "a fuel or diesel spill on the ground",
    "an oil slick spreading across water",
    "oil pollution floating on the surface of water",
    "a leaking oil or fuel storage container",
    "an overturned tanker leaking fuel",

    # Chemical and liquid spills
    "a chemical spill spreading across the ground",
    "a leaking industrial chemical container",
    "a hazardous liquid spill",
    "a wastewater discharge or sewage spill",

    # Water and environmental pollution
    "polluted water with visible contamination",
    "discoloured water caused by visible pollution",
    "industrial waste discharged into water",
    "an environmental pollution incident affecting land",

    # Other environmental conditions
    "dead fish or wildlife in an outdoor environment",
    "visible damage to natural vegetation",
    "a clean natural outdoor environment",
    "a clean desert landscape without visible pollution",
    "a clean body of water without visible pollution",

    # Non-environmental scenes
    "an animal or wildlife in a natural environment",
    "a person or portrait",
    "a vehicle or machinery without visible environmental damage",
    "an indoor scene without visible environmental pollution"
]


# --------------------------------------------------
# Category mapping
# --------------------------------------------------

ENVIRONMENTAL_CATEGORY_MAP = {

    # Waste
    "plastic waste and plastic litter dumped outdoors": "Plastic Waste",
    "glass bottles and broken glass scattered outdoors": "Glass Waste",
    "metal scrap and discarded metal objects": "Metal Waste",
    "paper and cardboard waste dumped outdoors": "Paper / Cardboard Waste",
    "food waste and organic rubbish": "Food / Organic Waste",
    "construction debris and rubble dumped outdoors": "Construction Waste",
    "discarded electronic equipment and electronic waste": "Electronic Waste",
    "mixed household garbage and rubbish dumped outdoors": "Mixed Waste",
    "hazardous waste and chemical waste containers": "Potentially Hazardous Waste",

    # Fire
    "an active fire burning grass or dry vegetation": "Vegetation Fire",
    "an active wildfire or desert vegetation fire": "Wildfire",
    "a fire burning a pile of dumped rubbish": "Waste Fire",
    "a fire burning waste materials": "Waste Fire",
    "smoke rising from a fire": "Smoke / Possible Fire",
    "burnt vegetation and fire damage after a fire": "Fire Damage",
    "a controlled campfire with visible flames": "Campfire / Open Burning",

    # Oil and fuel
    "an oil spill on the ground or desert soil": "Land Oil Spill",
    "a fuel or diesel spill on the ground": "Fuel Spill",
    "an oil slick spreading across water": "Water Oil Spill",
    "oil pollution floating on the surface of water": "Water Oil Pollution",
    "a leaking oil or fuel storage container": "Oil / Fuel Leak",
    "an overturned tanker leaking fuel": "Fuel Leak",

    # Chemical spills
    "a chemical spill spreading across the ground": "Chemical Spill",
    "a leaking industrial chemical container": "Chemical Leak",
    "a hazardous liquid spill": "Hazardous Liquid Spill",
    "a wastewater discharge or sewage spill": "Wastewater / Sewage Spill",

    # Water pollution
    "polluted water with visible contamination": "Water Pollution",
    "discoloured water caused by visible pollution": "Possible Water Pollution",
    "industrial waste discharged into water": "Industrial Water Pollution",

    # Other environmental incidents
    "an environmental pollution incident affecting land": "Land Pollution",
    "dead fish or wildlife in an outdoor environment": "Possible Wildlife Impact",
    "visible damage to natural vegetation": "Vegetation Damage"
}


NON_ENVIRONMENTAL_LABELS = {
    "a clean natural outdoor environment",
    "a clean desert landscape without visible pollution",
    "a clean body of water without visible pollution",
    "an animal or wildlife in a natural environment",
    "a person or portrait",
    "a vehicle or machinery without visible environmental damage",
    "an indoor scene without visible environmental pollution"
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
# Analyse environmental incident image
# --------------------------------------------------

def analyze_incident_image(image_path, incident_details=None):

    try:

        image_path = Path(image_path)

        if not image_path.is_file():
            raise FileNotFoundError(
                f"Incident image not found: {image_path}"
            )

        with Image.open(image_path) as source_image:
            image = source_image.convert("RGB")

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

        top_result = results[0]
        top_matches = results[:3]

        detected_label = top_result["label"]
        similarity_score = float(top_result["score"])

        second_score = (
            float(results[1]["score"])
            if len(results) > 1
            else 0.0
        )

        top_matches_text = "; ".join(
            f'{item["label"]} ({float(item["score"]):.3f})'
            for item in top_matches
        )

        # --------------------------------------------------
        # Determine whether classification is sufficiently
        # distinguishable from competing classifications.
        # --------------------------------------------------

        score_margin = similarity_score - second_score

        uncertain = (
            similarity_score < 0.20
            or score_margin < 0.03
        )

        if uncertain:

            return {
                "is_waste_detected": None,
                "detected_category": "Uncertain / Unclassified",
                "suggested_risk": "Not assessed",
                "confidence": similarity_score,
                "observations": (
                    "The image could not be classified reliably. "
                    "The automated classification is inconclusive. "
                    f"Leading matches: {top_matches_text}."
                ),
                "recommended_action": (
                    "Request a clearer photograph and arrange "
                    "manual environmental assessment."
                ),
                "requires_human_review": True,
                "incident_context": incident_context,
                "model_name": MODEL_NAME
            }

        # --------------------------------------------------
        # Non-environmental scenes
        # --------------------------------------------------

        if detected_label in NON_ENVIRONMENTAL_LABELS:

            return {
                "is_waste_detected": False,
                "detected_category": "No clear environmental incident detected",
                "suggested_risk": "Not assessed",
                "confidence": similarity_score,
                "observations": (
                    "The image does not clearly show a supported "
                    "environmental incident category."
                ),
                "recommended_action": (
                    "Request a clearer photograph showing "
                    "the reported environmental issue."
                ),
                "requires_human_review": True,
                "incident_context": incident_context,
                "model_name": MODEL_NAME
            }

        # --------------------------------------------------
        # Environmental incident detected
        # --------------------------------------------------

        detected_category = ENVIRONMENTAL_CATEGORY_MAP.get(
            detected_label,
            "Other Environmental Incident"
        )

        is_fire = any(
            word in detected_label.lower()
            for word in ("fire", "burning", "smoke", "campfire")
        )

        is_spill = any(
            word in detected_label.lower()
            for word in ("spill", "oil", "fuel", "chemical", "leaking")
        )

        if is_fire:
            incident_type = "Fire / Smoke"

        elif is_spill:
            incident_type = "Spill / Leak"

        elif "water" in detected_label.lower():
            incident_type = "Water Pollution"

        else:
            incident_type = "Solid Waste / Environmental Pollution"

        observations = (
            f"The image classification suggests a possible "
            f"{detected_category.lower()} incident. "
            "This is an automated preliminary finding "
            "and requires physical verification."
        )

        return {
            "is_waste_detected": True,
            "detected_category": detected_category,
            "incident_type": incident_type,
            "suggested_risk": "Not assessed",
            "confidence": similarity_score,
            "observations": observations,
            "recommended_action": (
                "Refer the incident to a Response Officer "
                "for verification and environmental assessment."
            ),
            "requires_human_review": True,
            "incident_context": incident_context,
            "model_name": MODEL_NAME
        }

    except Exception as error:

        return {
            "is_waste_detected": None,
            "detected_category": "Analysis unavailable",
            "incident_type": "Unclassified",
            "suggested_risk": "Not assessed",
            "confidence": None,
            "observations": str(error),
            "recommended_action": "Manual review required.",
            "requires_human_review": True,
            "model_name": MODEL_NAME
        }
