"""Reviewer backends for the frozen PhysFix agent-judge protocol.

The prompt, evidence packet, schema and validator are identical across
backends. Only the transport/model configuration changes.
"""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any

import requests


def _data_url(path: Path) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def _json_from_text(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1]
        text = text.rsplit("```", 1)[0]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise
        return json.loads(text[start:end + 1])


def _usage_gpt(value: dict | None) -> dict:
    value = value or {}
    return {
        "input_tokens": value.get("input_tokens"),
        "output_tokens": value.get("output_tokens"),
        "billed_cost": None,
        "currency": None,
        "price_version": None,
    }


def _usage_qwen(value: dict | None) -> dict:
    value = value or {}
    return {
        "input_tokens": value.get("prompt_tokens"),
        "output_tokens": value.get("completion_tokens"),
        "billed_cost": None,
        "currency": None,
        "price_version": None,
    }


def _gpt_text(response: dict) -> str:
    parts = []
    for item in response.get("output", []):
        if item.get("type") != "message":
            continue
        for content in item.get("content", []):
            if content.get("type") == "output_text":
                parts.append(content.get("text", ""))
    return "".join(parts)


def _qwen_text(response: dict) -> str:
    choices = response.get("choices") or []
    if not choices:
        raise ValueError("Qwen response has no choices")
    content = choices[0].get("message", {}).get("content", "")
    if isinstance(content, list):
        return "".join(
            part.get("text", "") for part in content
            if isinstance(part, dict) and part.get("type") in ("text", "output_text")
        )
    return content


def _mock(config: dict, prompt: str, images: list[Path], context: dict) -> dict:
    contract = context["contract"]
    source_ids = context["source_evidence_ids"]
    output_ids = context["output_evidence_ids"]
    evidence_ids = source_ids + output_ids
    criteria = []
    for criterion in contract["criteria"]:
        criteria.append({
            "criterion_id": criterion["criterion_id"],
            "degree": "unassessable",
            "source_evidence_ids": source_ids,
            "output_evidence_ids": output_ids,
            "observation": "Mock backend: no visual judgment was made.",
            "claim_scope": "unassessable",
            "output_interval_s": None,
            "remaining_uncertainty": "Mock run only; not a real review.",
        })
    return {
        "answer": {
            "criteria": criteria,
            "target_event": {
                "status": "uncertain",
                "evidence_ids": evidence_ids,
                "notes": "Mock backend.",
            },
            "positive_task_change": {
                "status": "unknown",
                "evidence_ids": evidence_ids,
                "notes": "Mock backend.",
            },
            "new_defects": {
                "physical": "unchecked",
                "appearance": "unchecked",
                "evidence_ids": evidence_ids,
                "notes": "Mock backend.",
            },
            "limitations": "Mock backend; this record is not a real visual review.",
        },
        "usage": {
            "input_tokens": None,
            "output_tokens": None,
            "billed_cost": None,
            "currency": None,
            "price_version": None,
        },
        "request_id": "mock-request",
        "provider_model": "mock-reviewer",
    }


def _gpt(config: dict, prompt: str, images: list[Path], context: dict) -> dict:
    key = os.environ.get(config.get("api_key_env", ""), "")
    if not key:
        raise RuntimeError("Missing API key env: " + str(config.get("api_key_env")))
    content: list[dict[str, Any]] = [{"type": "input_text", "text": prompt}]
    for image in images:
        content.append({"type": "input_image", "image_url": _data_url(image)})
    payload = {
        "model": config["model"],
        "reasoning": {"effort": config.get("reasoning_effort", "xhigh")},
        "max_output_tokens": config.get("max_output_tokens", 12000),
        "input": [{"role": "user", "content": content}],
        "tools": [],
        "stream": False,
    }
    response = requests.post(
        config["base_url"].rstrip("/") + "/responses",
        json=payload,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        timeout=(10, config.get("timeout_seconds", 1200)),
    )
    response.raise_for_status()
    data = response.json()
    text = _gpt_text(data)
    return {
        "answer": _json_from_text(text),
        "usage": _usage_gpt(data.get("usage")),
        "request_id": data.get("id", ""),
        "provider_model": data.get("model", config["model"]),
    }


def _qwen(config: dict, prompt: str, images: list[Path], context: dict) -> dict:
    key = os.environ.get(config.get("api_key_env", ""), "")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
    for image in images:
        content.append({"type": "image_url", "image_url": {"url": _data_url(image)}})
    payload: dict[str, Any] = {
        "model": config["model"],
        "messages": [{"role": "user", "content": content}],
        "temperature": config.get("temperature", 0.0),
        "top_p": config.get("top_p", 1.0),
        "max_tokens": config.get("max_output_tokens", 8192),
        "seed": config.get("seed", 20261207),
    }
    extra = config.get("extra_body") or {}
    if extra:
        payload.update(extra)
    response = requests.post(
        config["base_url"].rstrip("/") + "/chat/completions",
        json=payload,
        headers=headers,
        timeout=(10, config.get("timeout_seconds", 1200)),
    )
    response.raise_for_status()
    data = response.json()
    return {
        "answer": _json_from_text(_qwen_text(data)),
        "usage": _usage_qwen(data.get("usage")),
        "request_id": data.get("id", ""),
        "provider_model": data.get("model", config["model"]),
    }


def call(config: dict, prompt: str, images: list[Path], context: dict) -> dict:
    backend = config.get("backend")
    if backend == "mock":
        return _mock(config, prompt, images, context)
    if backend == "gpt_responses":
        return _gpt(config, prompt, images, context)
    if backend == "qwen_chat":
        return _qwen(config, prompt, images, context)
    raise ValueError("Unknown backend: " + str(backend))
