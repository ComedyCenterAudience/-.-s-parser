import os, re, csv, sys
from pathlib import Path
from bs4 import BeautifulSoup

# ---------- НАСТРОЙКИ ----------
BASE_DIR = r"C:\Users\rewhe\Desktop\pravosudie\vcode"
OUTPUT_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "relevant_cases_classified2.csv")

# ---------- РАСШИРЕННЫЕ ПАТТЕРНЫ (с учетом антитеррористического законодательства) ----------
KEY_PATTERNS = [
    (r"(не\s+оборудованы?|не\s+оснащены?|отсутствуют?)\s+.*?камерами?\s+видеонаблюдения", "отсутствие камер"),
    (r"камеры?\s+не\s+(работали|функционировали|были\s+установлены)", "камеры не работали"),
    (r"отсутствие\s+системы\s+видеонаблюдения", "отсутствие системы"),
    (r"обязать\s+(установить|оснастить|оборудовать)\s+(камерами?|системой\s+видеонаблюдения)", "обязать установить"),
    (r"п\.\s*6\.48\s+СП\s+118\.13330", "ссылка на СП 118 (видеонаблюдение)"),
    (r"требованиями\s+к\s+антитеррористической\s+защищенности.*?видеонаблюдение", "АТЗ + видеонаблюдение"),
    (r"Постановлением\s+Правительства\s+РФ\s+№\s*1006", "Постановление №1006 (АТЗ)"),
    (r"охранная\s+сигнализация.*?видеонаблюдение", "сигнализация+видео"),
    (r"не\s+обеспечивают\s+зону\s+обзора", "плохой обзор камер"),
    (r"установленные\s+видеокамеры\s+не\s+обеспечивают", "недостаточный обзор"),
    (r"помещение\s+для\s+охраны\s+с\s+установкой\s+видеонаблюдения", "комната охраны с видео"),
]

# Слова для подтверждения, что речь о школе (должно встретиться хотя бы одно)
SCHOOL_KEYWORDS = [
    r"\bшкол[а-я]+\b", r"\bлице[йе]\b", r"\bгимнази[яи]\b", r"\bСОШ\b", r"\bобщеобразовательн(ое|ой|ая)\b",
    r"\bучащи[ехся]?\b", r"\bобучающие[сся]\b", r"\bобразовательн(ое|ой|ая)\s+учреждени[ее]\b",
    r"\bучебн(ое|ый)\s+заведени[ее]\b", r"\bнесовершеннолетни[ех]\b.*?\bшкол[аы]\b",
]

# Слова-исключения (если есть, то дело НЕ про школу)
EXCLUDE_KEYWORDS = [
    r"\bдошкольн(ое|ый|ая)\b", r"\bдетск(ий|ая|ое)\s+сад[а]?\b", r"\bДОУ\b", r"\bясли\b", r"\bдошкольник[а-я]?\b",
]

# Паттерны для определения типа истца/заявителя
PROSECUTOR_PATTERNS = [
    r"\bпрокурор\b", r"в\s+интересах\s+неопределенного\s+круга\s+лиц", r"заместитель\s+прокурора",
    r"проверк[ау]\s+показала", r"бездействие\s+ответчиков", r"акт\s+проверки",
]

PRIVATE_PATTERNS = [
    r"\bродител[ья]\b", r"\bмать\b", r"\bотец\b", r"\bзаконн(ый|ая)\s+представител[ья]\b",
    r"\bистец\b", r"\bчастн(ое|ая)\s+лицо\b", r"\bкомпенсаци[яю]\s+моральн(ого|ой)\s+вреда\b",
]

def extract_text(soup):
    for tag in soup(["script", "style", "header", "footer", "nav"]):
        tag.decompose()
    return soup.get_text(separator=" ")

def classify_case(text_lower):
    """Определяет тип иска: 'prosecutor', 'private' или 'unknown'"""
    if re.search(r'|'.join(PROSECUTOR_PATTERNS), text_lower):
        return "prosecutor"
    elif re.search(r'|'.join(PRIVATE_PATTERNS), text_lower):
        return "private"
    else:
        return "unknown"

def is_school_case(text_lower):
    """Проверяет, что текст относится к школе, а не к детсаду."""
    school_found = any(re.search(kw, text_lower) for kw in SCHOOL_KEYWORDS)
    excluded_found = any(re.search(ex, text_lower) for ex in EXCLUDE_KEYWORDS)
    return school_found and not excluded_found

# ---------- ОСНОВНАЯ ЛОГИКА ----------
html_files = []
for root, dirs, files in os.walk(BASE_DIR):
    if "_Videonablyudenie_v_skole" in root:
        for f in files:
            if f.endswith(".html"):
                html_files.append(os.path.join(root, f))

print(f"Найдено HTML-файлов: {len(html_files)}")
if not html_files:
    sys.exit(0)

relevant = []
for path in html_files:
    try:
        with open(path, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f, "lxml")
    except:
        continue

    text = extract_text(soup)
    text_lower = text.lower()

    # 1. Проверка на школу (отсев детсадов)
    if not is_school_case(text_lower):
        continue

    # 2. Поиск по ключевым паттернам видеонаблюдения
    matched = [desc for pat, desc in KEY_PATTERNS if re.search(pat, text_lower)]
    if not matched:
        continue

    # 3. Определение округа и ID
    district = "unknown"
    parts = Path(path).parts
    for p in parts:
        if "_Videonablyudenie_v_skole" in p:
            district = p.replace("_Videonablyudenie_v_skole", "")
            break
    cid = Path(path).stem

    # 4. Классификация типа иска
    case_type = classify_case(text_lower)

    relevant.append((cid, district, path, "; ".join(matched), case_type))

print(f"Релевантных дел (школа + видеонаблюдение): {len(relevant)}")

with open(OUTPUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["ID", "Округ", "Путь к файлу", "Паттерны", "Тип иска"])
    writer.writerows(relevant)

print(f"Список сохранён в {OUTPUT_CSV}")