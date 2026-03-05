"""Data models for the Personal Knowledge Graph."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class RelationshipType(Enum):
    """Types of relationships between notes."""

    RELATED_TO = "related_to"
    DEPENDS_ON = "depends_on"
    SUPPORTS = "supports"


@dataclass
class Note:
    """A single note in the knowledge graph."""

    id: str
    title: str
    content: str
    tags: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class Link:
    """A directional relationship between two notes."""

    id: str
    source_id: str
    target_id: str
    relationship: RelationshipType
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
