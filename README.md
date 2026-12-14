# Track Azure OpenAI token usage with Python

Run two prompts against a model deployed in Microsoft Foundry. The script prints each answer, shows its token usage and estimated cost, and appends one row per request to `token_usage.csv`.

## Lab

<!-- Add the published blog post URL here. -->

## Run locally

You'll need to the following to run locally:

- Python 3.11 or newer
- [uv](https://docs.astral.sh/uv/getting-started/installation/) installed
- Your deployment endpoint and name
- Azure API key.

From the folder containing `track_tokens.py`, run the the following command.

`uv run --with openai track_tokens.py`

Paste the full endpoint from your deployment's **Details** tab. The deployment name defaults to `gpt-5.4-mini`. Paste the API key at the hidden prompt.

Enter the input, cached input, and output rates in USD per million tokens for your model and deployment type. Use the [Azure OpenAI pricing page](https://azure.microsoft.com/en-us/pricing/details/azure-openai/).

Press **Enter** at each prompt to try the examples. The terminal shows the combined estimated cost for this run. The CSV keeps the usage history across runs.
