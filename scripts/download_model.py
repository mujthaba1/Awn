
from pathlib import Path
from huggingface_hub import snapshot_download

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_ID = "openai/clip-vit-base-patch32"

MODEL_DIR = BASE_DIR / "models" / "clip-vit-base-patch32"


def download_model():

    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Downloading model: {MODEL_ID}")
    print(f"Destination: {MODEL_DIR}")

    snapshot_download(
        repo_id=MODEL_ID,
        local_dir=str(MODEL_DIR)
    )

    print("Model downloaded successfully.")


if __name__ == "__main__":
    download_model()
