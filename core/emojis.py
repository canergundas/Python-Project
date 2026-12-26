"""The emojis in the icon picker and the names used to search them."""

from core.links import fold

SECTIONS = {
    "Work": """
        📄 page document|📝 note writing|📚 books course|📖 book reading|📓 notebook
        📒 notebook yellow|📋 clipboard list|📁 folder|📌 pin important|📎 paperclip
        ✅ done finished|📅 calendar date|⏰ alarm clock|⏳ hourglass time|📊 chart|📈 rising chart
        📉 falling chart|💼 work briefcase|🎓 graduation school|🏫 school|🎒 backpack school
        🔬 science microscope|🧪 experiment chemistry|🧮 calculation abacus|📐 ruler geometry
        🔢 numbers math|💻 computer|📱 phone|🔋 battery|💡 idea light bulb|🔍 search magnifier
        🔒 lock private|🔑 key|🔧 wrench settings|🔨 hammer|🧰 toolbox|🔗 link chain|📦 box package
        📬 mail|📣 announcement|💰 money|💳 card payment|🧾 receipt invoice|🛒 shopping cart
        🎯 target goal|🏆 trophy award|🥇 medal first|🚀 rocket launch""",
    "Faces and people": """
        😀 smiling face|😂 laughing|😊 happy|😍 in love|😎 cool glasses|🤔 thinking|😴 sleeping
        😭 crying|😡 angry|😱 shocked fear|🥳 celebration party|🤓 studious glasses|🤖 robot
        👻 ghost|👀 eyes look|🧠 brain|👍 like okay|👎 dislike|👏 applause|🙏 please thanks
        💪 strength muscle sport|👋 hello hand|🤝 agreement hand|👤 person|👥 people team|👶 baby
        👪 family|❤ heart love|💔 broken heart|💬 speech message|💤 sleep|💯 hundred full score""",
    "Nature and animals": """
        🌱 sprout plant|🌳 tree|🌲 pine tree|🌵 cactus|🌸 flower|🌹 rose|🌻 sunflower
        🍀 clover luck|🍁 leaf autumn|🌍 world earth|🌙 moon night|⭐ star|🌞 sun|⛅ cloud weather
        🌧 rain|⛄ snowman winter|🔥 fire|💧 water drop|🌊 wave sea|🌈 rainbow|⚡ lightning energy
        🐶 dog|🐱 cat|🐭 mouse|🐰 rabbit|🦊 fox|🐻 bear|🐼 panda|🦁 lion|🐸 frog|🐧 penguin|🐦 bird
        🦉 owl|🦋 butterfly|🐝 bee|🐢 turtle|🐍 snake python|🐟 fish|🐬 dolphin|🐴 horse""",
    "Food": """
        🍎 apple|🍋 lemon|🍌 banana|🍉 watermelon|🍇 grapes|🍓 strawberry|🥑 avocado|🥕 carrot
        🍞 bread|🧀 cheese|🍳 egg breakfast|🍕 pizza|🍔 hamburger|🍜 soup pasta|🍲 meal pot
        🥗 salad|🍰 cake|🎂 birthday cake|🍫 chocolate|🍪 cookie|☕ coffee tea|🍵 tea|🥤 drink
        🍽 plate meal""",
    "Travel and activities": """
        🏠 house home|🏢 building office|🏥 hospital health|🏛 museum history|🏰 castle
        🏖 beach holiday|🏔 mountain|🗺 map travel|🧭 compass|🚗 car|🚌 bus|🚆 train|✈ plane
        🚢 ship ferry|🚲 bicycle|⛺ tent camping|⚽ football ball|🏀 basketball|🎾 tennis
        🏊 swimming|🏃 running sport|🧘 yoga|🎮 game|🎲 dice game|♟ chess|🎬 film cinema
        🎵 music note|🎸 guitar|🎨 painting art|📷 photo camera|🎁 gift|🎉 celebration party""",
}


def is_emoji(text: str) -> bool:
    """Is this one of the emojis in the icon picker?"""
    return any(text in emojis for _, emojis in find_emojis(""))


def find_emojis(query: str) -> list[tuple[str, list[str]]]:
    """The emojis whose name contains query, with their sections: [(section, [emoji])].

    Has no empty sections.
    """
    found = []
    for section, text in SECTIONS.items():
        entries = [
            entry.strip().split(" ", 1)
            for line in text.strip().split("\n")
            for entry in line.split("|")
        ]
        emojis = [emoji for emoji, names in entries if fold(query) in fold(names)]
        if emojis:
            found.append((section, emojis))
    return found
