"""Model backend: asks any OpenAI-compatible chat endpoint to draft a blueprint for one opportunity.

Configuration comes only from environment variables, never from files:
  TF_LLM_BASE_URL   for example http://localhost:11434/v1 for a local model server
  TF_LLM_MODEL      model name
  TF_LLM_API_KEY    optional bearer token
The draft is written as a normal blueprint folder and then goes through exactly the same gates as a
catalog blueprint (patch applies, feature tests fail before and pass after, no regressions, mutation
score, novelty, variation). Failed drafts are retried with the gate output as feedback.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

PROMPT = """You write feature-development tasks for the {repo} repository at commit {commit}.
Opportunity: {opportunity} ({note}). Evidence: {evidence}.
Relevant source excerpts:
{context}

Return one JSON object with keys:
  "id" (kebab-case), "title", "category", "subsystem", "difficulty", "public_api" (list),
  "novelty_probes" (list of regexes that would match the new code), "spec" (markdown requirement
  document: API, behaviour, edge cases, error shape, examples, non-goals),
  "solution_patch" (unified diff against the commit, library source only),
  "tests" (list of {{"dest": repository path, "content": vitest file}}).
Tests must fail on the untouched commit, pass with the patch, use no network and no randomness.
{feedback}"""


class LLMNotConfigured(RuntimeError):
    pass


def settings() -> dict:
    base = os.environ.get("TF_LLM_BASE_URL")
    model = os.environ.get("TF_LLM_MODEL")
    if not base or not model:
        raise LLMNotConfigured("set TF_LLM_BASE_URL and TF_LLM_MODEL to use the model backend")
    return {"base": base.rstrip("/"), "model": model, "key": os.environ.get("TF_LLM_API_KEY", "")}


def complete(prompt: str, cfg: dict, timeout: float = 600) -> str:
    body = json.dumps({"model": cfg["model"], "temperature": 0.2,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(f"{cfg['base']}/chat/completions", data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    if cfg["key"]:
        req.add_header("Authorization", f"Bearer {cfg['key']}")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read())
    return data["choices"][0]["message"]["content"]


def parse_reply(text: str) -> dict:
    fenced = re.search(r"```(?:json)?\s*(\{[\s\S]+\})\s*```", text)
    raw = fenced.group(1) if fenced else text[text.find("{"): text.rfind("}") + 1]
    draft = json.loads(raw)
    for key in ("id", "title", "category", "subsystem", "difficulty", "public_api", "novelty_probes",
                "spec", "solution_patch", "tests"):
        if key not in draft:
            raise ValueError(f"model reply is missing {key!r}")
    return draft


def write_draft(draft: dict, out_root: Path, opportunity: str) -> Path:
    root = out_root / draft["id"]
    (root / "tests").mkdir(parents=True, exist_ok=True)
    (root / "spec.md").write_text(draft["spec"])
    (root / "solution.patch").write_text(draft["solution_patch"])
    entries = []
    for i, t in enumerate(draft["tests"]):
        name = f"tests/feature-{i}.test.ts"
        (root / name).write_text(t["content"])
        entries.append(f'{{ src = {json.dumps(name)}, dest = {json.dumps(t["dest"])} }}')
    meta = [
        f'id = {json.dumps(draft["id"])}',
        f'title = {json.dumps(draft["title"])}',
        f'category = {json.dumps(draft["category"])}',
        f'subsystem = {json.dumps(draft["subsystem"])}',
        f'difficulty = {json.dumps(draft["difficulty"])}',
        f'opportunity = {json.dumps(opportunity)}',
        f'public_api = {json.dumps(draft["public_api"])}',
        f'novelty_probes = {json.dumps(draft["novelty_probes"])}',
        'source = "llm"',
        "",
        "[files]",
        f"tests = [{', '.join(entries)}]",
        "",
    ]
    (root / "blueprint.toml").write_text("\n".join(meta))
    return root


def draft_blueprint(opportunity: dict, context: str, repo: str, commit: str, out_root: Path,
                    feedback: str = "") -> Path:
    cfg = settings()
    prompt = PROMPT.format(repo=repo, commit=commit, opportunity=opportunity["id"], note=opportunity["note"],
                           evidence=opportunity["evidence"], context=context,
                           feedback=f"Your previous draft failed these checks:\n{feedback}" if feedback else "")
    return write_draft(parse_reply(complete(prompt, cfg)), out_root, opportunity["id"])
