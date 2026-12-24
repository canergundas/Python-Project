from dataclasses import dataclass


@dataclass
class Block:
    type: str = "text"      # text h1 h2 bullet number todo quote code
    text: str = ""
    checked: bool = False
