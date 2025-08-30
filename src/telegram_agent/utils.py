from __future__ import annotations
import importlib
import json
import re
from pathlib import Path
from typing import Dict, Any, List, Optional, Type

from pydantic import BaseModel, create_model

HASHTAG_RE = re.compile(r"#([A-Za-z0-9_]+)")


def parse_hashtags(text: Optional[str]) -> List[str]:
    if not text:
        return []
    # preserve order, unique
    seen, out = set(), []
    for tag in HASHTAG_RE.findall(text):
        if tag not in seen:
            seen.add(tag)
            out.append(tag)
    return out


def load_local_template(tag: str, templates_dir: Path) -> Optional[str]:
    for ext in (".md", ".txt", ".prompt"):
        p = templates_dir / f"{tag}{ext}"
        if p.is_file():
            return p.read_text(encoding="utf-8")
    return None


def build_prompt(tag: str, variables: Dict[str, Any], templates_dir: Path) -> str:
    local = load_local_template(tag, templates_dir)
    if local:
        try:
            return local.format(**variables)
        except Exception:
            pass
        return local + "\n\n" + json.dumps(variables, ensure_ascii=False)
    return (
        f"Template: #{tag}\n\n"
        f"Context:\n{json.dumps(variables, ensure_ascii=False, indent=2)}\n\n"
        "Return a concise, structured response in the schema provided."
    )


def import_by_path(path: str) -> Type[BaseModel]:
    """
    path format: 'package.module:ClassName'
    returns the class (must subclass BaseModel)
    """
    module_path, cls_name = path.split(":")
    mod = importlib.import_module(module_path)
    cls = getattr(mod, cls_name)
    assert issubclass(cls, BaseModel), "Imported class must be a Pydantic BaseModel"
    return cls


def resolve_response_model(
    tag: str, tag_model_paths: Dict[str, str]
) -> Type[BaseModel]:
    if tag in tag_model_paths:
        return import_by_path(tag_model_paths[tag])
    # Fallback generic structured model (still Pydantic)
    return create_model(f"{tag}_Response", text=(str, ...), meta=(dict, None))
