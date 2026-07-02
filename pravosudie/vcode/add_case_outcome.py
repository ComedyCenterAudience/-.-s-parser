import csv
import re
from bs4 import BeautifulSoup
from pathlib import Path

INPUT_CSV = "relevant_cases_parents_prosecutor.csv"   # измените на ваш файл
OUTPUT_CSV = "relevant_cases_with_outcome.csv"        # результат

# Паттерны для поиска исхода "обязать" (удовлетворение иска)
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

# Паттерны для "оставить без изменения" (апелляция/кассация)
UPHOLD_PATTERNS = [
    r"оставить\s+без\s+изменения",
    r"решение\s+.*?\s+оставить\s+без\s+изменения",
    r"определение\s+.*?\s+оставить\s+без\s+изменения",
]

def extract_resolution_part(text_lower):
    """
    Извлекает часть текста после слов-маркеров резолютивной части:
    «решил», «определил», «определила», «апелляционное определение»
    Возвращает фрагмент (первые 3000 символов после маркера).
    """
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
            # берем кусок после маркера, до 3000 символов
            return text_lower[start:start+3000]
    return text_lower  # если маркер не найден, ищем по всему тексту

def determine_outcome(text_lower):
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

    # Добавляем новую колонку, если её нет
    new_fieldnames = list(fieldnames)
    if "Результат" not in new_fieldnames:
        new_fieldnames.append("Результат")

    updated_rows = []
    error_count = 0

    for row in rows:
        html_path = row.get("Путь к файлу", "")
        if not html_path or not Path(html_path).exists():
            print(f"Файл не найден: {html_path}, результат не определён")
            row["Результат"] = "не определено"
            updated_rows.append(row)
            error_count += 1
            continue

        text = extract_text_from_html(html_path)
        if text is None:
            row["Результат"] = "не определено"
            updated_rows.append(row)
            error_count += 1
            continue

        outcome = determine_outcome(text)
        row["Результат"] = outcome
        updated_rows.append(row)
        if outcome != "не определено":
            print(f"ID {row['ID']}: {outcome}")

    # Сохраняем результат
    with open(OUTPUT_CSV, "w", encoding="utf-8-sig", newline="") as outfile:
        writer = csv.DictWriter(outfile, fieldnames=new_fieldnames)
        writer.writeheader()
        writer.writerows(updated_rows)

    print(f"\nОбработано: {len(rows)}")
    print(f"Ошибок: {error_count}")
    print(f"Результат сохранён в {OUTPUT_CSV}")

if __name__ == "__main__":
    main()