from dataclasses import dataclass, field


@dataclass
class ParsedBlock:
    page: int
    text: str
    block_type: str = "paragraph"
    metadata: dict = field(default_factory=dict)
