"""Bir sayfayı Markdown metnine çevirir."""
from core.document import LIST_TYPES, Document


def to_markdown(title, blocks):
    document = Document(blocks)
    result = "# " + title + "\n"
    previous = None
    for i, block in enumerate(blocks):
        # Aynı listenin maddeleri bitişik, diğer bloklar boş satırla ayrılır.
        same_list = block.type == previous and block.type in LIST_TYPES
        result += ("" if same_list else "\n") + to_line(block, document.number(i)) + "\n"
        previous = block.type
    return result


def to_line(block, number):
    if block.type == "code":
        fence = "```"
        while fence in block.text:    # kodun içinde ``` varsa daha uzun çit gerekir
            fence += "`"
        return f"{fence}\n{block.text}\n{fence}"
    if block.type == "quote":
        return "> " + block.text.replace("\n", "\n> ")
    prefix = {
        "h1": "# ",
        "h2": "## ",
        "bullet": "- ",
        "number": f"{number}. ",
        "todo": "- [x] " if block.checked else "- [ ] ",
    }.get(block.type, "")
    return prefix + block.text
