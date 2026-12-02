import modal

image = modal.Image.debian_slim(python_version="3.11").pip_install_from_requirements("requirements.txt")

app = modal.App("llm-eval-harness", image=image)

secrets = [modal.Secret.from_name("eval-harness-secrets")]  # LANGFUSE keys, VLLM_ENDPOINT, OPENAI_API_KEY

@app.function(
    secrets=secrets,
    timeout=7200,
    cpu=4,
    memory=8192,
)
def run_full_eval(model: str = "llama-3.1-8b"):
    import subprocess
    result = subprocess.run(
        ["python", "harness/run.py", "--model", model, "--suite", "full"],
        capture_output=True, text=True, cwd="/app"
    )
    return {
        "model": model,
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr
    }

@app.function(
    secrets=secrets,
    schedule=modal.Cron("0 4 * * *"),  # 4 AM UTC
    timeout=7200,
)
def nightly_full_eval():
    models = ["llama-3.1-8b", "gpt-4o-mini", "mistral-nemo-12b"]
    results = []
    for model in models:
        results.append(run_full_eval.remote(model))
    # Aggregate and post to Slack/Langfuse
    return results

@app.function(
    secrets=secrets,
    timeout=3600,
)
@modal.asgi_app()
def fastapi_app():
    from api.main import app as fastapi_app
    return fastapi_app

# For CI: modal run llm-eval-harness::run_full_eval --model llama-3.1-8b