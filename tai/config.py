import os
import json
import requests
import inquirer
from rich.console import Console
from rich.panel import Panel

CONFIG_DIR = os.path.expanduser("~/.config/tai")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
CONSOLE = Console()

MODELS = {
    "openai": [
        "gpt-5.5", "gpt-5.5-pro", "gpt-5.4", "gpt-5.4-pro", "gpt-5.4-mini", "gpt-5.4-nano",
        "gpt-5", "gpt-5-mini", "gpt-5-nano", "o4-mini", "o3", "o3-pro",
        "gpt-4.1", "gpt-4.1-mini", "gpt-4.1-nano", "gpt-4o-mini"
    ],
    "google": ["gemini-2.5-flash", "gemini-2.5-pro"],
    "anthropic": ["claude-3-5-sonnet-latest", "claude-3-5-haiku-latest", "claude-3-opus-latest"],
    "openrouter": [], # Fetched dynamically
    "ollama": [], # Models handled by ollama instance, usually can just type the name, we can also query the API if needed
    "llama": [], # Models handled by llama instance
}

def fetch_openrouter_models():
    """Fetches the list of models from OpenRouter API."""
    try:
        response = requests.get("https://openrouter.ai/api/v1/models", timeout=10)
        response.raise_for_status()
        data = response.json()
        return [model["id"] for model in data.get("data", [])]
    except Exception as e:
        CONSOLE.print(f"[bold red]Failed to fetch OpenRouter models: {e}[/bold red]")
        return ["openai/gpt-4o-mini", "anthropic/claude-3.5-sonnet", "google/gemini-2.5-flash"]

def load_config():
    """
    Loads the configuration from the config file.
    Returns the config dictionary or None if it doesn't exist or is invalid.
    """
    if not os.path.exists(CONFIG_PATH):
        return None
    try:
        with open(CONFIG_PATH, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        CONSOLE.print(
            Panel(
                f"[bold red]Error reading config file at {CONFIG_PATH}: {e}. Please fix or delete it.[/bold red]",
                title="Configuration Error",
                border_style="red",
            )
        )
        return None

def create_config():
    """
    Prompts the user to create a new configuration file and saves it.
    """
    CONSOLE.print(
        Panel(
            "[bold yellow]Welcome to tAI! Let's set up your configuration.[/bold yellow]",
            title="tAI Setup",
            border_style="yellow",
        )
    )

    questions = [
        inquirer.List(
            "provider",
            message="Choose your AI provider",
            choices=list(MODELS.keys()),
        ),
    ]
    answers = inquirer.prompt(questions)
    provider = answers["provider"]

    if provider == "openrouter":
        CONSOLE.print("[bold yellow]Fetching OpenRouter models...[/bold yellow]")
        fetched_models = fetch_openrouter_models()

        search_answer = inquirer.prompt([
            inquirer.Text("search", message="Enter text to search models (leave empty for all)")
        ])
        search_term = search_answer["search"].strip().lower()

        if search_term:
            MODELS["openrouter"] = [m for m in fetched_models if search_term in m.lower()]
            if not MODELS["openrouter"]:
                CONSOLE.print("[bold red]No models matched your search. Showing all models.[/bold red]")
                MODELS["openrouter"] = fetched_models
        else:
            MODELS["openrouter"] = fetched_models

    model_choices = MODELS.get(provider, [])
    if model_choices:
        model_questions = [
            inquirer.List(
                "model_choice",
                message="Choose a model (or enter a custom model name)",
                choices=model_choices + ["custom"],
            ),
        ]
        answers.update(inquirer.prompt(model_questions))
        if answers["model_choice"] == "custom":
            custom_answer = inquirer.prompt(
                [inquirer.Text("model", message="Enter custom model name")]
            )
            answers["model"] = custom_answer["model"].strip()
        else:
            answers["model"] = answers["model_choice"]
    else:
        answers.update(
            inquirer.prompt([inquirer.Text("model", message="Enter model name")])
        )

    base_url = None
    if provider in ["ollama", "llama"]:
        default_url = "http://localhost:11434/v1" if provider == "ollama" else "http://localhost:8080/v1"
        url_answer = inquirer.prompt(
            [inquirer.Text("base_url", message=f"Enter {provider} base URL", default=default_url)]
        )
        base_url = url_answer["base_url"].strip()

        # Local models usually don't need an API key
        key_answer = inquirer.prompt(
            [inquirer.Password("api_key", message=f"Enter your {provider.capitalize()} API key (optional, press Enter to skip)")]
        )
        api_key = key_answer["api_key"].strip() or "dummy_key"
        answers["api_key"] = api_key
    else:
        answers.update(
            inquirer.prompt(
                [inquirer.Password("api_key", message=f"Enter your {provider.capitalize()} API key")]
            )
        )

    config = {
        "provider": answers["provider"],
        "api_key": answers["api_key"],
        "model": answers["model"],
    }

    if base_url:
        config["base_url"] = base_url

    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=4)

    CONSOLE.print(
        Panel(
            f"[bold green]Configuration saved successfully to {CONFIG_PATH}.\nYou can now run 'tai <your-query>'.[/bold green]",
            title="Setup Complete",
            border_style="green",
        )
    )
