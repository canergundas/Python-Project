"""Bir sayfanın blokları ve üzerlerindeki işlemler. Arayüzü bilmez.

İç içe yapı düz bir listeyle tutulur: bir bloğun altındakiler, ondan hemen sonra gelen ve
indent değeri daha büyük olan bloklardır.
"""
import json
from dataclasses import dataclass, replace

# Enter'a basınca aynı türle devam eden bloklar
LIST_TYPES = ("bullet", "number", "todo", "toggle")
SHORTCUTS = {
    "# ": "h1", "## ": "h2", "### ": "h3",
    "- ": "bullet", "* ": "bullet", "+ ": "bullet", "1. ": "number",
    "[] ": "todo", "> ": "toggle", '" ': "quote", "---": "divider",
}
MAX_INDENT = 8


@dataclass
class Block:
    type: str = "text"      # text h1 h2 h3 bullet number todo toggle quote callout code divider
    text: str = ""
    checked: bool = False   # yalnızca todo
    indent: int = 0         # kaç kademe içeride
    color: str = ""         # "red" yazı rengi, "red_back" arka plan
    open: bool = True       # yalnızca toggle

    def extra(self):
        """Veritabanındaki extra sütunu: type, text ve checked dışındaki alanlar."""
        return json.dumps({"indent": self.indent, "color": self.color, "open": self.open})

    @classmethod
    def load(cls, type, text, checked, extra="{}"):
        return cls(type, text, bool(checked), **json.loads(extra))


class Document:
    """i, first ve last blok sıralarıdır (last dahil); cursor yazı içindeki imleç yeridir.

    İşlemler imlecin gideceği (blok, imleç) yerini, yapacak iş yoksa None döndürür.
    """

    def __init__(self, blocks=None):
        self.blocks = blocks or [Block()]
        self.undo_steps = []    # blok listesinin eski kopyaları
        self.redo_steps = []
        self.typing = None      # şu an yazı yazılan bloğun sırası

    # --- İç içe yapı ---

    def children_end(self, i):
        """i'nin son alt bloğundan sonraki sıra."""
        end = i + 1
        while end < len(self.blocks) and self.blocks[end].indent > self.blocks[i].indent:
            end += 1
        return end

    def range_end(self, first, last):
        """Seçili blokların ve bütün alt bloklarının bittiği yer."""
        return max(self.children_end(i) for i in range(first, last + 1))

    def visible(self):
        """Her blok için: ekranda mı, yoksa kapalı bir açılır listenin içinde mi?"""
        result = []
        closed = None    # içinde olduğumuz kapalı listenin girintisi
        for block in self.blocks:
            if closed is not None and block.indent <= closed:
                closed = None
            result.append(closed is None)
            if closed is None and block.type == "toggle" and not block.open:
                closed = block.indent
        return result

    def neighbor(self, i, step):
        """step yönündeki (-1 yukarı, 1 aşağı) ilk görünen blok; yoksa None."""
        visible = self.visible()
        i += step
        while 0 <= i < len(self.blocks):
            if visible[i]:
                return i
            i += step
        return None

    def fix_indents(self):
        """Hiçbir blok üstündekinden bir kademeden fazla içeride olamaz."""
        limit = 0
        for block in self.blocks:
            block.indent = min(block.indent, limit, MAX_INDENT)
            limit = block.indent + 1

    def reveal(self, i):
        """i'yi gizleyen kapalı listeleri açar."""
        level = self.blocks[i].indent
        for block in reversed(self.blocks[:i]):
            if block.indent < level:
                level = block.indent
                block.open = True

    # --- Yazma ---

    def set_text(self, i, text):
        if text == self.blocks[i].text:
            return
        if self.typing != i:    # aynı bloğa arka arkaya yazılan harfler tek adım sayılır
            self.remember()
            self.typing = i
        self.blocks[i].text = text

    def end_typing(self):
        self.typing = None

    def split(self, i, cursor):
        """Enter."""
        self.remember()
        block = self.blocks[i]
        if block.type == "code":
            block.text = block.text[:cursor] + "\n" + block.text[cursor:]
            return i, cursor + 1
        if block.type in LIST_TYPES and not block.text:    # boş madde önce dışarı çıkar, sonra listeyi bitirir
            if block.indent:
                self.shift_range(i, self.children_end(i), -1)
            else:
                block.type = "text"
                block.checked = False
            return i, 0

        new_type = block.type if block.type in LIST_TYPES else "text"
        if cursor == 0 and block.text:    # başta Enter: üstüne boş blok, yazı türünü korur
            self.blocks.insert(i, Block(new_type, indent=block.indent))
            return i + 1, 0
        new = Block(new_type, block.text[cursor:], indent=block.indent)
        block.text = block.text[:cursor]
        place = i + 1
        end = self.children_end(i)
        if block.type == "toggle" and not block.open:
            place = end
        elif block.type == "toggle" or end > i + 1:    # alt bloklar yerinde kalsın diye onların başına girer
            new.indent = min(block.indent + 1, MAX_INDENT)
            if block.type == "toggle":
                new.type = "text"
        self.blocks.insert(place, new)
        return place, 0

    def insert_after(self, i, new=None):
        """Bloğun ve alt bloklarının altına new bloklarını, verilmezse boş metin bloğu ekler."""
        self.remember()
        place = self.children_end(i)
        new = [replace(b, indent=b.indent + self.blocks[i].indent) for b in new or [Block()]]
        self.blocks[place:place] = new
        self.fix_indents()
        last = place + len(new) - 1
        self.reveal(last)
        return last, len(new[-1].text)

    def insert_divider(self, i):
        """Ayraç ekler: boş bloğun yerine, yazı varsa altına. Yazmaya devam için altında boş blok açılır."""
        if self.blocks[i].text:
            i = self.insert_after(i)[0]
        else:
            self.remember()
        self.blocks[i].type = "divider"
        self.blocks[i].checked = False
        self.blocks.insert(i + 1, Block(indent=self.blocks[i].indent))
        return i + 1, 0

    def merge_up(self, i):
        """Blok başında Backspace: önce tür, sonra girinti kalkar, sonra üsttekiyle birleşir."""
        block = self.blocks[i]
        if block.type != "text":
            self.remember()
            block.type = "text"
            block.checked = False
            return i, 0
        if block.indent:
            self.remember()
            self.shift_range(i, self.children_end(i), -1)
            return i, 0
        above = self.neighbor(i, -1)
        return None if above is None else self.join(above, i)

    def merge_down(self, i):
        """Blok sonunda Delete: alttaki blok buraya eklenir."""
        below = self.neighbor(i, 1)
        return None if below is None else self.join(i, below)

    def join(self, above, i):
        self.remember()
        first, second = self.blocks[above], self.blocks[i]
        if "divider" in (first.type, second.type):    # ayraçla birleşilmez, ayraç silinir
            gone = i if second.type == "divider" else above
            del self.blocks[gone]
            self.fix_indents()
            return (above, len(first.text)) if gone == i else (i - 1, 0)
        cursor = len(first.text)
        first.text += second.text
        end = self.children_end(i)
        del self.blocks[i]
        self.shift_range(i, end - 1, first.indent - second.indent)    # alt bloklar birleşen bloğun altında kalır
        return above, cursor

    def shortcut(self, i, cursor):
        """İmlecin solunda "# " gibi bir kısayol varsa bloğun türünü değiştirir."""
        block = self.blocks[i]
        prefix = block.text[:cursor]
        type = SHORTCUTS.get(prefix)
        if type is None or block.type == "code" or (type == "divider" and block.text != prefix):
            return None
        self.remember()
        block.type = type
        block.text = block.text[cursor:]
        block.checked = False
        if type != "divider":
            return i, 0
        self.blocks.insert(i + 1, Block(indent=block.indent))
        return i + 1, 0

    def insert_blocks(self, i, cursor, new):
        """Yapıştırma. Boş metin bloğunun yerine, değilse imlecin olduğu yere girer."""
        self.remember()
        block = self.blocks[i]
        if len(new) == 1 and new[0].type == "text" and block.type != "divider":
            block.text = block.text[:cursor] + new[0].text + block.text[cursor:]
            return i, cursor + len(new[0].text)
        rest = block.text[cursor:]
        cursor_end = len(new[-1].text)
        block.text = block.text[:cursor]
        end = self.children_end(i)
        indent = block.indent
        start = i + 1
        if block.type == "text" and not block.text:
            start = i                      # boş bloğun yerine
        elif block.type == "toggle" and not block.open:
            start = end                    # kapalı listenin altına
        elif end > i + 1:
            indent += 1                    # alt blokları varsa onların başına
        new = [replace(b, indent=b.indent + indent) for b in new]
        if rest:
            new.append(Block(text=rest, indent=indent))
        self.blocks[start:max(start, i + 1)] = new
        self.fix_indents()
        last = start + len(new) - 1 - bool(rest)
        self.reveal(last)
        return last, cursor_end

    # --- Seçili bloklar ---

    def set_type(self, first, type, last=None):
        self.remember()
        for block in self.blocks[first:(first if last is None else last) + 1]:
            block.type = type
            block.checked = False

    def set_color(self, first, last, color):
        self.remember()
        for block in self.blocks[first:last + 1]:
            block.color = color

    def toggle(self, i):
        """Yapılacak kutusunu işaretler ya da açılır listeyi açıp kapatır."""
        self.remember()
        block = self.blocks[i]
        if block.type == "toggle":
            block.open = not block.open
        else:
            block.checked = not block.checked

    def shift(self, first, last, step):
        """Tab (step 1) ve Shift+Tab (step -1). Yapılamıyorsa False."""
        block = self.blocks[first]
        if step == 1 and (first == 0 or block.indent > self.blocks[first - 1].indent or block.indent == MAX_INDENT):
            return False
        if step == -1 and block.indent == 0:
            return False
        self.remember()
        self.shift_range(first, self.range_end(first, last), step)
        self.reveal(first)
        return True

    def shift_range(self, start, end, step):
        for block in self.blocks[start:end]:
            block.indent = max(0, block.indent + step)
        self.fix_indents()

    def move_to(self, first, last, gap):
        """Blokları alt bloklarıyla gap sırasındaki bloğun önüne taşır; yeni ilk sırayı döndürür."""
        end = self.range_end(first, last)
        if first <= gap <= end:
            return first
        self.remember()
        moved = self.blocks[first:end]
        next_to = self.blocks[gap if gap < len(self.blocks) else self.neighbor(gap, -1)]
        change = next_to.indent - moved[0].indent    # yeni komşusuyla aynı hizaya gelir
        for block in moved:
            block.indent = max(0, block.indent + change)
        del self.blocks[first:end]
        start = gap if gap < first else gap - len(moved)
        self.blocks[start:start] = moved
        self.fix_indents()
        return start

    def move_step(self, first, last, step):
        """Alt+Yukarı / Alt+Aşağı: görünen bir sıra taşır; yeni ilk sırayı döndürür."""
        end = self.range_end(first, last)
        if step == -1:
            above = self.neighbor(first, -1)
            return first if above is None else self.move_to(first, last, above)
        if end == len(self.blocks):
            return first
        below = self.neighbor(end, 1)
        return self.move_to(first, last, len(self.blocks) if below is None else below)

    def delete(self, first, last):
        self.remember()
        above = self.neighbor(first, -1)
        del self.blocks[first:self.range_end(first, last)]
        if not self.blocks:
            self.blocks.append(Block())
        self.fix_indents()
        i = 0 if above is None else above
        return i, 0 if above is None else len(self.blocks[i].text)

    def duplicate(self, first, last):
        """Kopyaları hemen altına koyar; kopyaların (ilk, son) sırasını döndürür."""
        self.remember()
        end = self.range_end(first, last)
        copies = [replace(block) for block in self.blocks[first:end]]
        self.blocks[end:end] = copies
        self.fix_indents()
        return end, end + len(copies) - 1

    # --- Bilgi ---

    def number(self, i):
        """Numaralı maddenin kendi listesindeki sırası."""
        indent = self.blocks[i].indent
        count = 1
        for block in reversed(self.blocks[:i]):
            if block.indent < indent or (block.indent == indent and block.type != "number"):
                break
            count += block.indent == indent
        return count

    def count(self, first, last):
        """Seçili blokların (kelime, karakter) sayısı."""
        text = "\n".join(block.text for block in self.blocks[first:last + 1])
        return len(text.split()), len(text.replace("\n", ""))

    # --- Geri alma ---

    def remember(self):
        """Değişiklikten hemen önce çağrılır."""
        self.undo_steps.append([replace(block) for block in self.blocks])
        self.redo_steps.clear()
        self.typing = None

    def undo(self):
        return self.go_back(self.undo_steps, self.redo_steps)

    def redo(self):
        return self.go_back(self.redo_steps, self.undo_steps)

    def go_back(self, source, target):
        while source and source[-1] == self.blocks:    # hiçbir şey değiştirmemiş işlemler atlanır
            source.pop()
        if not source:
            return False
        target.append(self.blocks)
        self.blocks = source.pop()
        self.typing = None
        return True
