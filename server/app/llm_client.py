from __future__ import annotations

import os
from functools import lru_cache
from typing import Optional

from openai import OpenAI


@lru_cache
def get_openai_client() -> Optional[OpenAI]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    return OpenAI(api_key=api_key)


def build_system_prompt_with_llm(
    template_text: str,
    file_content: str,
    category_id: str,
    model: str = "gpt-4.1-mini",
) -> Optional[str]:
    """
    Use an LLM to turn template + raw context into a concise, structured system prompt.
    Returns None if no OPENAI_API_KEY is configured.
    """
    client = get_openai_client()
    if client is None:
        return None

    prompt = f"""
You are a prompt engineer.

You are given:
- A category identifier: {category_id!r}
- A category template that describes the agent role and how it should write.
- Raw context extracted from user-uploaded files.

Your task:
- Produce a SINGLE system prompt string that:
  - Clearly states the agent's role and audience.
  - Specifies tone, style, and constraints from the template.
  - Summarizes ONLY the most important facts from the context that the agent must respect.
  - Organizes information with short paragraphs and bullet lists where helpful.
- Do NOT include the original template or the raw context verbatim.
- Keep the result under ~600 words.

Category template:
---
{template_text}
---

Raw context:
---
{file_content}
---

Now write the final system prompt string only.
"""

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You create high-quality system prompts for AI agents."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
    )

    content = response.choices[0].message.content if response.choices else None
    return content.strip() if content else None

