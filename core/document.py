"""Bir sayfanın blokları ve üzerlerindeki işlemler. Arayüzü bilmez."""
from copy import deepcopy
from dataclasses import dataclass

LIST_TYPES = ("bullet", "number", "todo")
SHORTCUTS = {"# ": "h1", "## ": "h2", "- ": "bullet", "1. ": "number", "[] ": "todo", "> ": "quote"}


@dataclass
class Block:
    type: str = "text"      # text h1 h2 bullet number todo quote code
    text: str = ""
    checked: bool = False


class Document:
    """i her zaman bloğun sırası, cursor ise yazı içindeki imleç yeridir."""

    def __init__(self, blocks=None):
        self.blocks = blocks or [Block()]
        self.undo_steps = []    # blok listesinin eski kopyaları
        self.redo_steps = []
        self.typing = None      # şu an yazı yazılan bloğun sırası

    def remember(self):
        """Değişiklikten hemen önce çağrılır."""
        self.undo_steps.append(deepcopy(self.blocks))
        self.redo_steps.clear()
        self.typing = None

    def set_text(self, i, text):
        if text == self.blocks[i].text:
            return
        if self.typing != i:    # aynı bloğa arka arkaya yazılan harfler tek adım sayılır
            self.remember()
            self.typing = i
        self.blocks[i].text = text

    def end_typing(self):
        self.typing = None

    def set_type(self, i, type):
        self.remember()
        self.blocks[i].type = type
        self.blocks[i].checked = False

    def toggle(self, i):
        self.remember()
        self.blocks[i].checked = not self.blocks[i].checked

    def split(self, i, cursor):
        """Enter. İmlecin gideceği (blok, imleç) yerini döndürür."""
        self.remember()
        block = self.blocks[i]
        if block.type == "code":
            block.text = block.text[:cursor] + "\n" + block.text[cursor:]
            return i, cursor + 1
        if block.type in LIST_TYPES and not block.text:    # boş madde listeyi bitirir
            block.type = "text"
            block.checked = False
            return i, 0
        new_type = block.type if block.type in LIST_TYPES else "text"
        self.blocks.insert(i + 1, Block(new_type, block.text[cursor:]))
        block.text = block.text[:cursor]
        return i + 1, 0

    def insert_after(self, i):
        """Altına boş metin bloğu ekler (kod bloğundan çıkmak için)."""
        self.remember()
        self.blocks.insert(i + 1, Block())
        return i + 1, 0

    def merge_up(self, i):
        """Blok başında Backspace. Yeni (blok, imleç) yerini, yapacak iş yoksa None döndürür."""
        block = self.blocks[i]
        if block.type != "text":    # önce özel tür kalkar, sonraki Backspace birleştirir
            self.remember()
            block.type = "text"
            block.checked = False
            return i, 0
        if i == 0:
            return None
        self.remember()
        above = self.blocks[i - 1]
        cursor = len(above.text)
        above.text += block.text
        del self.blocks[i]
        return i - 1, cursor

    def move(self, i, new_i):
        if new_i == i or not 0 <= new_i < len(self.blocks):
            return i
        self.remember()
        self.blocks.insert(new_i, self.blocks.pop(i))
        return new_i

    def shortcut(self, i):
        """Metin bloğu "# " gibi bir kısayolla başlıyorsa türünü değiştirir."""
        block = self.blocks[i]
        if block.type != "text":
            return False
        for prefix, type in SHORTCUTS.items():
            if block.text.startswith(prefix):
                self.remember()
                block.type = type
                block.text = block.text[len(prefix):]
                return True
        return False

    def number(self, i):
        """Numaralı maddenin kendi listesindeki sırası."""
        first = i
        while first > 0 and self.blocks[first - 1].type == "number":
            first -= 1
        return i - first + 1

    def undo(self):
        return self.go_back(self.undo_steps, self.redo_steps)

    def redo(self):
        return self.go_back(self.redo_steps, self.undo_steps)

    def go_back(self, source, target):
        if not source:
            return False
        target.append(self.blocks)
        self.blocks = source.pop()
        self.typing = None
        return True
