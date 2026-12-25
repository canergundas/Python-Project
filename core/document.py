"""Bir sayfanın blokları ve üzerlerindeki işlemler. Arayüzü bilmez.

İç içe yapı düz bir listeyle tutulur: bir bloğun altındakiler, ondan hemen sonra gelen ve
indent değeri daha büyük olan bloklardır.
"""
import json
from dataclasses import dataclass, replace

from core.styles import DIGITS, change_color, change_style, clean, fill, find_mark, follow_text, has_style

# Enter'a basınca aynı türle devam eden bloklar
LIST_TYPES = ("bullet", "number", "todo", "toggle")
SHORTCUTS = {
    "# ": "h1", "## ": "h2", "### ": "h3",
    "- ": "bullet", "* ": "bullet", "+ ": "bullet", "1. ": "number",
    "[] ": "todo", "> ": "toggle", '" ': "quote", "---": "divider",
}
ATOMIC = ("divider", "page", "image", "table")    # içine yazılamayan, yalnızca bütün olarak seçilen bloklar
MAX_INDENT = 8


@dataclass
class Block:
    type: str = "text"      # text h1 h2 h3 bullet number todo toggle quote callout code divider page image table
    text: str = ""
    checked: bool = False   # yalnızca todo
    indent: int = 0         # kaç kademe içeride
    color: str = ""         # "red" yazı rengi, "red_back" arka plan
    open: bool = True       # yalnızca toggle
    styles: str = ""        # her harfin biçimi (core/styles.py)
    page: int = 0           # yalnızca page: bağlantının açtığı sayfa; yazısı o sayfanın adıdır
    image: str = ""         # yalnızca image: görselin core/images.py içindeki adı; yazısı görselin açıklamasıdır
    size: int = 0           # yalnızca image: genişliği, sayfanın yüzdesi; 0 kendi boyu
    header: bool = False    # yalnızca table: ilk satır başlık mı
    icon: str = ""          # yalnızca callout: değiştirilmiş simgesi

    def extra(self):
        """Veritabanındaki extra sütunu: type, text ve checked dışındaki alanlar."""
        return json.dumps({"indent": self.indent, "color": self.color, "open": self.open, "styles": self.styles,
                           "page": self.page, "image": self.image, "size": self.size, "header": self.header, "icon": self.icon})

    @classmethod
    def load(cls, type, text, checked, extra="{}"):
        return cls(type, text, bool(checked), **json.loads(extra))

    def part(self, start, end=None):
        """Yazının start-end arasını taşıyan kopya."""
        return replace(self, text=self.text[start:end], styles=clean(self.styles[start:end]))

    def add(self, other):
        """other'ın yazısını biçimiyle birlikte sona ekler."""
        if self.type != "code":
            self.styles = clean(fill(self.text, self.styles) + fill(other.text, other.styles))
        self.text += other.text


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

    def set_text(self, i, text, cursor=None):
        """cursor: değişiklikten sonraki imleç yeri; verilmezse yazının sonu."""
        if text == self.blocks[i].text:
            return
        if self.typing != i:    # aynı bloğa arka arkaya yazılan harfler tek adım sayılır
            self.remember()
            self.typing = i
        block = self.blocks[i]
        block.styles = follow_text(block.text, block.styles, text, len(text) if cursor is None else cursor)
        block.text = text

    def end_typing(self):
        self.typing = None

    def cut(self, i, start, end):
        """start-end arasındaki seçili yazıyı siler; hatırlamak çağıranın işidir."""
        block = self.blocks[i]
        self.blocks[i] = block.part(0, start)
        self.blocks[i].add(block.part(end))

    def split(self, i, cursor, end=None):
        """Enter. cursor-end arası seçiliyse önce silinir."""
        if self.blocks[i].type in ATOMIC:
            return self.insert_after(i)
        self.remember()
        if end is not None:
            self.cut(i, cursor, end)
        block = self.blocks[i]
        if block.type == "code":
            block.text = block.text[:cursor] + "\n" + block.text[cursor:]    # kodda biçim yoktur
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
        new = Block(new_type, indent=block.indent)
        new.add(block.part(cursor))
        self.blocks[i] = block.part(0, cursor)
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
        self.reveal(place)
        return place + len(new) - 1, len(new[-1].text)

    def insert_atomic(self, i, new):
        """Ayraç, sayfa bağlantısı, görsel ya da tablo ekler: boş metin bloğunun yerine, doluysa altına. Altında boş blok açılır."""
        if self.blocks[i].text or self.blocks[i].type in ATOMIC:
            i = self.insert_after(i)[0]
        else:
            self.remember()
        self.blocks[i] = replace(new, indent=self.blocks[i].indent)
        self.blocks.insert(i + 1, Block(indent=self.blocks[i].indent))
        return i + 1, 0

    def merge_up(self, i):
        """Blok başında Backspace: önce tür, sonra girinti kalkar, sonra üsttekiyle birleşir."""
        block = self.blocks[i]
        if block.type != "text":
            self.remember()
            block.type = "text"
            block.checked = False
            block.page = 0
            block.image = ""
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
        if first.type in ATOMIC or second.type in ATOMIC:    # bunlarla birleşilmez, kendileri silinir
            gone = i if second.type in ATOMIC else above
            del self.blocks[gone]
            self.fix_indents()
            return (above, len(first.text)) if gone == i else (i - 1, 0)
        cursor = len(first.text)
        first.add(second)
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
        block = self.blocks[i] = block.part(cursor)
        block.type = type
        block.checked = False
        if type != "divider":
            return i, 0
        self.blocks.insert(i + 1, Block(indent=block.indent))
        return i + 1, 0

    def insert_blocks(self, i, cursor, new, end=None):
        """Yapıştırma. Boş metin bloğunun yerine, değilse imlecin olduğu yere girer; cursor-end arası silinir."""
        if self.blocks[i].type in ATOMIC:
            return self.insert_after(i, new)
        self.remember()
        if end is not None:
            self.cut(i, cursor, end)
        block = self.blocks[i]
        if len(new) == 1 and new[0].type == "text":
            self.blocks[i] = block.part(0, cursor)
            self.blocks[i].add(new[0])
            self.blocks[i].add(block.part(cursor))
            return i, cursor + len(new[0].text)
        rest = block.part(cursor)
        cursor_end = len(new[-1].text)
        block = self.blocks[i] = block.part(0, cursor)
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
        if rest.text:
            new.append(Block(text=rest.text, styles=rest.styles, indent=indent))
        self.blocks[start:max(start, i + 1)] = new
        self.fix_indents()
        self.reveal(start)
        return start + len(new) - 1 - bool(rest.text), cursor_end

    # --- Seçili bloklar ---

    def set_type(self, first, type, last=None):
        self.remember()
        for block in self.blocks[first:(first if last is None else last) + 1]:
            block.type = type
            block.checked = False
            block.page = 0
            block.image = ""
            if type == "code":
                block.styles = ""

    def set_style(self, first, last, style, start=0, end=None):
        """Bloklarda yazının start-end arasına biçimi verir; hepsinde zaten varsa kaldırır."""
        self.remember()
        blocks = [block for block in self.blocks[first:last + 1] if block.type != "code" and block.type not in ATOMIC]
        on = not all(has_style(block.text, block.styles, start, end, style) for block in blocks)
        for block in blocks:
            stop = len(block.text) if end is None else end
            block.styles = change_style(block.text, block.styles, start, stop, style, on)

    def set_text_color(self, i, start, end, color):
        self.remember()
        block = self.blocks[i]
        block.styles = change_color(block.text, block.styles, start, end, color)

    def set_letter_style(self, i, place, value):
        """Yeni yazılan harfin biçimi; yazma adımının parçasıdır, ayrı geri alınmaz."""
        block = self.blocks[i]
        styles = fill(block.text, block.styles)
        block.styles = clean(styles[:place] + DIGITS[value] + styles[place + 1:])

    def inline_mark(self, i, cursor):
        """İmlecin solunda **kalın** gibi bir yazı tamamlandıysa işaretleri siler ve biçimi verir."""
        block = self.blocks[i]
        found = None if block.type == "code" else find_mark(block.text, cursor)
        if found is None:
            return None
        start, mark, style = found
        self.remember()
        new = block.part(0, start)
        inside = block.part(start + len(mark), cursor - len(mark))
        inside.styles = change_style(inside.text, inside.styles, 0, len(inside.text), style, True)
        new.add(inside)
        end = len(new.text)
        new.add(block.part(cursor))
        self.blocks[i] = new
        return i, end

    def set_color(self, first, last, color):
        self.remember()
        for block in self.blocks[first:last + 1]:
            block.color = color

    def set_table(self, i, text, header):
        self.remember()
        self.blocks[i].text, self.blocks[i].header = text, header

    def set_icon(self, i, icon):
        self.remember()
        self.blocks[i].icon = icon

    def set_size(self, i, size):
        self.remember()
        self.blocks[i].size = size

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

    def set_titles(self, titles):
        """Sayfa bağlantılarının yazısını sayfaların bugünkü adına çevirir; geri alma adımı değildir."""
        for block in self.blocks:
            if block.type == "page":
                block.text = titles.get(block.page, block.text)

    def headings(self):
        return [(i, block) for i, block in enumerate(self.blocks) if block.type in ("h1", "h2", "h3") and block.text]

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

    def replace_all(self, blocks):
        """Eski sürüme dönüş: bütün blokları değiştirir; geri alınabilir."""
        self.remember()
        self.blocks = blocks or [Block()]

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
