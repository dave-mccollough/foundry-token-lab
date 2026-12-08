"""Run with python track_tokens.py after installing the openai package."""

import csv
import json
from decimal import Decimal
from getpass import getpass
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

from openai import APIError, OpenAI


PROMPTS = (
    "Explain what a token is in one sentence.",
    "Explain what a token is in one paragraph and give an example.",
)
LOG = Path("token_usage.csv")


def base_url(endpoint):
    """Accept a public Azure resource URL or its full Responses API endpoint."""
    url = urlsplit(endpoint.strip())
    azure_domains = (".services.ai.azure.com", ".openai.azure.com", ".cognitiveservices.azure.com")
    if url.scheme != "https" or not (url.hostname or "").endswith(azure_domains):
        raise ValueError("Paste the HTTPS endpoint from your Azure deployment's Details tab.")
    return f"https://{url.hostname}/openai/v1/"


def lab_prices():
    """Fetch the lab model's Global Standard USD list prices, using East US as reference."""
    meters = ("5.4 mini Inp Gl 1M Tokens", "5.4 mini cd Inp Gl 1M Tokens",
              "5.4 mini Opt Gl 1M Tokens")
    query = urlencode({"$filter": "armRegionName eq 'eastus' and contains(meterName, '5.4 mini')"})
    url = "https://prices.azure.com/api/retail/prices?" + query
    rates = {}
    while url:
        with urlopen(url, timeout=10) as page:
            data = json.load(page, parse_float=Decimal)
        for item in data["Items"]:
            meter = item["meterName"]
            if (meter in meters and item["productName"] == "Azure OpenAI GPT5"
                    and item["type"] == "Consumption" and item["currencyCode"] == "USD"
                    and item["unitOfMeasure"] == "1M" and item["tierMinimumUnits"] == 0):
                price = Decimal(item["retailPrice"])
                if price <= 0 or (meter in rates and rates[meter] != price):
                    raise ValueError("Unexpected or conflicting price for " + meter)
                rates[meter] = price
        url = data.get("NextPageLink")
    if any(meter not in rates for meter in meters):
        raise ValueError("The catalog did not return all three lab prices.")
    return tuple(rates[meter] for meter in meters)


def main():
    endpoint = base_url(input("Azure endpoint: "))
    deployment = input("Deployment name [gpt-5.4-mini]: ").strip() or "gpt-5.4-mini"
    key = getpass("Azure API key (hidden): ").strip()
    if not key:
        raise ValueError("An Azure API key is required.")

    print("Looking up gpt-5.4-mini Global Standard retail prices (East US reference)...")
    try:
        input_rate, cached_rate, output_rate = lab_prices()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"Pricing lookup failed: {error}. Retry later. No model requests sent.") from None
    print(f"USD per million tokens: input {input_rate}, cached input {cached_rate}, output {output_rate}")
    total = Decimal(0)

    with OpenAI(base_url=endpoint, api_key=key) as client, LOG.open(
        "a+", encoding="utf-8", newline=""
    ) as log:
        writer = csv.writer(log)
        if log.tell() == 0:
            writer.writerow(["response_id", "deployment", "input_tokens", "cached_input_tokens",
                             "output_tokens", "input_usd_per_million", "cached_usd_per_million",
                             "output_usd_per_million", "estimated_usd"])

        for number, suggested in enumerate(PROMPTS, start=1):
            print(f"\nSuggested prompt {number}: {suggested}")
            prompt = input("Press Enter to use it, or type your own: ").strip() or suggested
            response = client.responses.create(model=deployment, input=prompt, store=False)
            print(f"\n{response.output_text}")
            if response.model != "gpt-5.4-mini" and not response.model.startswith("gpt-5.4-mini-"):
                raise ValueError(f"Received {response.model}; this lab estimates gpt-5.4-mini only.")
            usage = response.usage
            if usage is None:
                raise ValueError("Azure returned no token counts. A full cost estimate is unavailable.")
            cached = usage.input_tokens_details.cached_tokens if usage.input_tokens_details else 0
            cost = ((usage.input_tokens - cached) * input_rate + cached * cached_rate
                    + usage.output_tokens * output_rate) / 1_000_000
            total += cost
            writer.writerow([response.id, deployment, usage.input_tokens, cached, usage.output_tokens,
                             input_rate, cached_rate, output_rate, cost])
            log.flush()
            print(f"Input tokens: {usage.input_tokens} (including {cached} cached)")
            print(f"Output tokens: {usage.output_tokens}")
            print(f"Estimated request cost: ${cost:.8f}")

    print(f"\nCombined estimated cost for these two requests: ${total:.8f}")
    print(f"Usage log: {LOG.resolve()}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, APIError) as error:
        raise SystemExit(f"Could not finish the lab: {error}") from None
    except (EOFError, KeyboardInterrupt):
        raise SystemExit("\nStopped.") from None
