"""Basit tablo bloğu. Tablo, bloğun yazısında durur: satırlar "\\n", hücreler "\\t" ile ayrılır.

Böylece kayıt, arama ve geri alma tablo için ayrıca bir şey yapmaz. Fonksiyonlar yeni yazıyı döndürür;
onu bloğa Document.set_text koyar.
"""
NEW = "\t\n\t\n\t"    # 3 satır, 2 sütun


def cells(text):
    """Hücreler; kısa satırlar boş hücreyle tamamlanır."""
    rows = [line.split("\t") for line in text.split("\n")]
    width = max(len(row) for row in rows)
    return [row + [""] * (width - len(row)) for row in rows]


def to_text(rows):
    return "\n".join("\t".join(" ".join(cell.split()) if set(cell) & set("\t\n") else cell for cell in row) for row in rows)


def set_cell(text, row, column, value):
    rows = cells(text)
    rows[row][column] = value
    return to_text(rows)


def insert_row(text, row):
    """row sırasına boş satır açar."""
    rows = cells(text)
    rows.insert(row, [""] * len(rows[0]))
    return to_text(rows)


def insert_column(text, column):
    return to_text([row[:column] + [""] + row[column:] for row in cells(text)])


def remove_row(text, row):
    """Son kalan satır silinmez."""
    rows = cells(text)
    if len(rows) > 1:
        del rows[row]
    return to_text(rows)


def remove_column(text, column):
    """Son kalan sütun silinmez."""
    rows = cells(text)
    if len(rows[0]) > 1:
        rows = [row[:column] + row[column + 1:] for row in rows]
    return to_text(rows)
