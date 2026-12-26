DUELS_CATALOG: dict[str, list[dict]] = {
    "boy_boy": [
        {"key": "tom_jerry", "role_1": "Tom", "role_2": "Jerri", "movie": "Tom va Jerri", "emoji": "🐱"},
        {"key": "ironman_cap", "role_1": "Temir Odam", "role_2": "Kapitan Amerika", "movie": "Qasoskorlar", "emoji": "🦾"},
        {"key": "batman_joker", "role_1": "Batman", "role_2": "Joker", "movie": "Qora ritsar", "emoji": "🦇"},
        {"key": "sherlock_watson", "role_1": "Sherlok Xolms", "role_2": "Doktor Vatson", "movie": "Sherlok Xolms", "emoji": "🕵️"},
        {"key": "dom_brian", "role_1": "Dom Toretto", "role_2": "Brayan O‘Konnor", "movie": "Forsaj", "emoji": "🏎️"},
        {"key": "shrek_donkey", "role_1": "Shrek", "role_2": "Eshak", "movie": "Shrek", "emoji": "👹"},
        {"key": "spiderman_venom", "role_1": "O‘rgimchak Odam", "role_2": "Venum", "movie": "O‘rgimchak Odam", "emoji": "🕷️"},
        {"key": "deadpool_wolverine", "role_1": "Deadpool", "role_2": "Rosomaxa", "movie": "Deadpool va Rosomaxa", "emoji": "⚔️"},
        {"key": "harry_ron", "role_1": "Garri Potter", "role_2": "Ron Uizli", "movie": "Garri Potter", "emoji": "🪄"},
        {"key": "naruto_sasuke", "role_1": "Naruto", "role_2": "Saske", "movie": "Naruto", "emoji": "🍥"},
        {"key": "jack_barbossa", "role_1": "Jek Chittak", "role_2": "Kapitan Barbossa", "movie": "Karib dengizi qaroqchilari", "emoji": "🏴‍☠️"},
        {"key": "neo_morpheus", "role_1": "Neo", "role_2": "Morfeus", "movie": "Matritsa", "emoji": "🕶️"},
    ],
    "boy_girl": [
        {"key": "mr_mrs_smith", "role_1": "Janob Smit", "role_2": "Xonim Smit", "movie": "Janob va Xonim Smit", "emoji": "🔫"},
        {"key": "jack_rose", "role_1": "Jek", "role_2": "Rouz", "movie": "Titanik", "emoji": "🚢"},
        {"key": "shrek_fiona", "role_1": "Shrek", "role_2": "Fiona", "movie": "Shrek", "emoji": "💚"},
        {"key": "spiderman_mj", "role_1": "O‘rgimchak Odam", "role_2": "MJ", "movie": "O‘rgimchak Odam", "emoji": "🕸️"},
        {"key": "aladdin_jasmine", "role_1": "Aladdin", "role_2": "Jasmin", "movie": "Aladdin", "emoji": "🧞"},
        {"key": "joker_harley", "role_1": "Joker", "role_2": "Harli Kvinn", "movie": "O‘z joniga qasd qiluvchilar", "emoji": "🃏"},
        {"key": "deadpool_vanessa", "role_1": "Deadpool", "role_2": "Vanessa", "movie": "Deadpool", "emoji": "❤️‍🔥"},
        {"key": "nick_judy", "role_1": "Nik Uayld", "role_2": "Judi Xopps", "movie": "Hayvonlar shahri (Zootopia)", "emoji": "🦊"},
        {"key": "flynn_rapunzel", "role_1": "Flinn Rayder", "role_2": "Rapunsel", "movie": "Chigal (Tangled)", "emoji": "🏮"},
        {"key": "ironman_pepper", "role_1": "Toni Stark", "role_2": "Pepper Potts", "movie": "Temir Odam", "emoji": "⚡"},
        {"key": "barbie_ken", "role_1": "Ken", "role_2": "Barbi", "movie": "Barbi", "emoji": "💖"},
        {"key": "leon_matilda", "role_1": "Leon", "role_2": "Matilda", "movie": "Leon", "emoji": "🪴"},
    ],
    "girl_girl": [
        {"key": "wednesday_enid", "role_1": "Wednesday", "role_2": "Enid", "movie": "Wednesday", "emoji": "🖤"},
        {"key": "elsa_anna", "role_1": "Elsa", "role_2": "Anna", "movie": "Muz yurak", "emoji": "❄️"},
        {"key": "maleficent_aurora", "role_1": "Maleficent", "role_2": "Avrora", "movie": "Maleficent", "emoji": "🪄"},
        {"key": "barbie_midge", "role_1": "Barbi", "role_2": "Mij", "movie": "Barbi", "emoji": "👑"},
        {"key": "harley_ivy", "role_1": "Harli Kvinn", "role_2": "Zaharli Pechak", "movie": "DC", "emoji": "🌿"},
        {"key": "blackwidow_wanda", "role_1": "Qora Beva", "role_2": "Vanda Maksimoff", "movie": "Qasoskorlar", "emoji": "🔥"},
        {"key": "moana_maui_girl", "role_1": "Moana", "role_2": "Te Fiti", "movie": "Moana", "emoji": "🌊"},
        {"key": "mirabel_isabela", "role_1": "Mirabel", "role_2": "Izabela", "movie": "Enkanto", "emoji": "🦋"},
        {"key": "gamora_nebula", "role_1": "Gamora", "role_2": "Nebula", "movie": "Galaktika qo‘riqchilari", "emoji": "🌌"},
        {"key": "hermione_ginny", "role_1": "Germiona", "role_2": "Jinni", "movie": "Garri Potter", "emoji": "✨"},
        {"key": "cruella_estella", "role_1": "Kruella", "role_2": "Baronesa", "movie": "Kruella", "emoji": "🐾"},
        {"key": "mulan_merida", "role_1": "Mulan", "role_2": "Merida", "movie": "Disney", "emoji": "🏹"},
    ],
}


def find_duel_key(duel_type: str, movie_title: str, role_1: str, role_2: str) -> str | None:
    """Match a stored duel back to its catalog key for image lookup."""
    items = DUELS_CATALOG.get(duel_type, [])
    m = movie_title.lower()
    r1 = role_1.lower()
    r2 = role_2.lower()
    for item in items:
        if item["movie"].lower() in m or item["role_1"].lower() in r1 or item["role_2"].lower() in r2:
            return item["key"]
    return None
