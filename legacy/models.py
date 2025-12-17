import requests
import json

def load_api_key(api_key_file: str = "D:\openai\OPENAI_API_KEY.txt") -> str:
    """Load OpenAI API key from file."""
    try:
        with open(api_key_file, 'r', encoding='utf-8') as f:
            return f.read().strip()
    except FileNotFoundError:
        print(f"Error: API key file not found: {api_key_file}")
        raise

def get_available_models():
    """Fetch and display available OpenAI models."""
    api_key = load_api_key()

    url = "https://api.openai.com/v1/models"
    headers = {
        "Authorization": f"Bearer {api_key}"
    }

    print("Fetching available models from OpenAI...")
    print()

    try:
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()

        data = response.json()
        models = data.get('data', [])

        if not models:
            print("No models found.")
            return

        # Sort models by ID
        models.sort(key=lambda x: x.get('id', ''))

        print(f"Found {len(models)} models:")
        print("=" * 80)
        print()

        # Group models by type
        gpt_models = []
        dalle_models = []
        whisper_models = []
        tts_models = []
        embedding_models = []
        other_models = []

        for model in models:
            model_id = model.get('id', '')

            if 'gpt' in model_id:
                gpt_models.append(model_id)
            elif 'dall-e' in model_id:
                dalle_models.append(model_id)
            elif 'whisper' in model_id:
                whisper_models.append(model_id)
            elif 'tts' in model_id:
                tts_models.append(model_id)
            elif 'embedding' in model_id or 'ada' in model_id:
                embedding_models.append(model_id)
            else:
                other_models.append(model_id)

        # Display grouped models
        if gpt_models:
            print("GPT Models (Chat/Completion):")
            print("-" * 80)
            for model_id in gpt_models:
                print(f"  • {model_id}")
            print()

        if dalle_models:
            print("DALL-E Models (Image Generation):")
            print("-" * 80)
            for model_id in dalle_models:
                print(f"  • {model_id}")
            print()

        if whisper_models:
            print("Whisper Models (Audio Transcription):")
            print("-" * 80)
            for model_id in whisper_models:
                print(f"  • {model_id}")
            print()

        if tts_models:
            print("TTS Models (Text-to-Speech):")
            print("-" * 80)
            for model_id in tts_models:
                print(f"  • {model_id}")
            print()

        if embedding_models:
            print("Embedding Models:")
            print("-" * 80)
            for model_id in embedding_models:
                print(f"  • {model_id}")
            print()

        if other_models:
            print("Other Models:")
            print("-" * 80)
            for model_id in other_models:
                print(f"  • {model_id}")
            print()

        print("=" * 80)
        print(f"Total: {len(models)} models")

    except requests.exceptions.HTTPError as e:
        print(f"HTTP Error: {e}")
        if e.response:
            print(f"Response: {e.response.text}")
    except requests.exceptions.RequestException as e:
        print(f"Request Error: {e}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    get_available_models()
