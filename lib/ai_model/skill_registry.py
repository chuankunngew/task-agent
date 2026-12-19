import logging
from pathlib import Path
from dataclasses import dataclass
from typing import Any


logger = logging.getLogger(__name__)

@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    body: str

def _parse_skill(path: Path) -> Skill:
    text = path.read_text(encoding="utf-8")

    if not text.startswith("---"):
        raise ValueError(f"{path}: skill markdowns must start with ---")
    
    _, header, body = text.split("---", 2)
    skill: dict[str, str] = {}

    for line in header.strip().splitlines():
        key, _, value = line.partition(":")
        skill[key.strip()] = value.strip()
    
    if not skill.get("name") or not skill.get("description"):
        raise ValueError(f"{path}: skill header needs both name and description")
    
    return Skill(skill["name"], skill["description"], body.strip())

class SkillRegistry:
    def __init__(self, skills: list[Skill]) -> None:
        self._skills = {s.name: s for s in skills}

    @classmethod
    def from_dir(cls, root: Path) -> "SkillRegistry":
        return cls([_parse_skill(skill_path) for skill_path in sorted(root.rglob("*.md"))])

    def names(self) -> list[str]:
        return list(self._skills)

    def index_text(self) -> str:
        if not self._skills:
            return ""
        
        lines = ["Available skills. Before starting a task that a skill covers, call load_skill and follow it:"]
        lines += [f"- {skill.name}: {skill.description}" for skill in self._skills.values()]

        return "\n".join(lines)

    def tool_schema(self) -> dict[str, Any]:
        return {
            "name": "load_skill",
            "description": (
                "Load the full step-by-step instructions of one of the available skills. Call it before "
                "starting a task that the skill covers, then follow the instructions it returns."
            ),
            "input_schema": {
                "type": "object",
                "properties": {"name": {"type": "string", "enum": self.names()}},
                "required": ["name"],
            },
        }

    def load(self, name: str) -> tuple[str, bool]:
        logger.info(f"Loading skill {name}...")

        skill = self._skills.get(name)
        if skill is None:
            return f"No such skill: {name!r}. Available: {', '.join(self._skills)}", True

        logger.info(f"Skill {name} found")
        return skill.body, False
