import csv
import re
from bs4 import BeautifulSoup
from pathlib import Path

INPUT_CSV = "relevant_cases_parents_prosecutor.csv"   # ваш файл после предыдущих шагов
OUTPUT_CSV = "relevant_cases_with_court_type.csv"     # результат

# Паттерны для определения инстанции
COURT_TYPE_PATTERNS = {
    "апелляция": [
        r"апелляционн(ое|ый|ая)\s+(определение|жалоба|инстанция)",
        r"суд\s+апелляционной\s+инстанции",
        r"апелляционн(ое|ый)\s+суд",
    ],
    "кассация": [
        r"кассационн(ое|ый|ая)\s+(определение|жалоба|инстанция)",
        r"суд\s+кассационной\s+инстанции",
        r"кассационн(ое|ый)\s+суд",
    ],
}

# Паттерны для исхода (как в предыдущем скрипте)
MANDATE_PATTERNS = [
    r"обязать",
    r"возложить\s+обязанность",
    r"удовлетворить",
    r"установить\s+(систему|камеры|видеонаблюдение)",
    r"оборудовать",
    r"обеспечить\s+(охрану|видеонаблюдение)",
    r"дооборудовать",
    r"оснастить",
]

UPHOLD_PATTERNS = [
    r"оставить\s+без\s+изменения",
    r"решение\s+.*?\s+оставить\s+без\s+изменения",
    r"определение\s+.*?\s+оставить\s+без\s+изменения",
]

def extract_resolution_part(text_lower):
    markers = [
        r"решил:",
        r"определил:",
        r"определила:",
        r"апелляционное\s+определение",
        r"кассационное\s+определение",
    ]
    for marker in markers:
        match = re.search(marker, text_lower)
        if match:
            start = match.end()
            return text_lower[start:start+3000]
    return text_lower

def get_court_type(text_lower):
    """Возвращает тип инстанции: 'основное', 'апелляция', 'кассация'."""
    for ct, patterns in COURT_TYPE_PATTERNS.items():
        if any(re.search(p, text_lower) for p in patterns):
            return ct
    return "основное"

def get_outcome(text_lower):
    resolution_text = extract_resolution_part(text_lower)
    has_mandate = any(re.search(p, resolution_text) for p in MANDATE_PATTERNS)
    has_uphold = any(re.search(p, resolution_text) for p in UPHOLD_PATTERNS)
    
    if has_mandate and has_uphold:
        return "обязать/оставить без изменения"
    elif has_mandate:
        return "обязать"
    elif has_uphold:
        return "оставить без изменения"
    else:
        return "не определено"

def extract_text_from_html(html_path):
    try:
        with open(html_path, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f, "lxml")
        for tag in soup(["script", "style", "header", "footer", "nav"]):
            tag.decompose()
        return soup.get_text(separator=" ").lower()
    except Exception as e:
        print(f"Ошибка чтения {html_path}: {e}")
        return None

def main():
    try:
        with open(INPUT_CSV, "r", encoding="utf-8-sig") as infile:
            reader = csv.DictReader(infile)
            fieldnames = reader.fieldnames
            rows = list(reader)
    except FileNotFoundError:
        print(f"Файл {INPUT_CSV} не найден.")
        return

    print(f"Загружено записей: {len(rows)}")

    # Добавляем новую колонку
    new_fieldnames = list(fieldnames)
    if "Тип дела / Результат" not in new_fieldnames:
        new_fieldnames.append("Тип дела / Результат")

    updated_rows = []
    error_count = 0

    for row in rows:
        html_path = row.get("Путь к файлу", "")
        if not html_path or not Path(html_path).exists():
            print(f"Файл не найден: {html_path}")
            row["Тип дела / Результат"] = "ошибка"
            updated_rows.append(row)
            error_count += 1
            continue

        text = extract_text_from_html(html_path)
        if text is None:
            row["Тип дела / Результат"] = "ошибка"
            updated_rows.append(row)
            error_count += 1
            continue

        court_type = get_court_type(text)
        outcome = get_outcome(text)
        combined = f"{court_type} / {outcome}"
        row["Тип дела / Результат"] = combined
        updated_rows.append(row)

        # Для отладки выводим изменения (необязательно)
        if outcome != "не определено":
            print(f"ID {row['ID']}: {combined}")

    with open(OUTPUT_CSV, "w", encoding="utf-8-sig", newline="") as outfile:
        writer = csv.DictWriter(outfile, fieldnames=new_fieldnames)
        writer.writeheader()
        writer.writerows(updated_rows)

    print(f"\nОбработано: {len(rows)}")
    print(f"Ошибок: {error_count}")
    print(f"Результат сохранён в {OUTPUT_CSV}")

if __name__ == "__main__":
    main()