import csv
import re
from bs4 import BeautifulSoup

INPUT_CSV = "relevant_cases_classified2.csv"
OUTPUT_CSV = "relevant_cases_classified_filtered.csv"

# Признаки уголовного приговора (ищем в тексте)
CRIMINAL_PATTERNS = [
    r"п р и г о в о р",          # с пробелами между буквами
    r"приговор",
    r"приговорил",
    r"приговорила",
    r"признать виновным",
    r"назначить наказание",
    r"уголовное дело",
    r"ст\.\s*\d+\s+ук\s+рф",
    r"преступление, предусмотренное",
]

# Перевод типа иска
TYPE_TRANSLATE = {
    "prosecutor": "прокурор",
    "private": "частный",
    "unknown": "неопределён",
}

def is_criminal_case(html_path):
    """Возвращает True, если HTML-файл содержит признаки уголовного приговора."""
    try:
        with open(html_path, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f, "lxml")
        text = soup.get_text(separator=" ").lower()
        for pattern in CRIMINAL_PATTERNS:
            if re.search(pattern, text):
                return True
    except Exception as e:
        print(f"Ошибка чтения {html_path}: {e}")
        # В случае ошибки лучше не удалять дело (ложноположительное срабатывание)
        return False
    return False

def main():
    kept_rows = []
    removed_count = 0
    total = 0

    with open(INPUT_CSV, "r", encoding="utf-8-sig") as infile:
        reader = csv.DictReader(infile)
        fieldnames = reader.fieldnames  # ожидаем: ID, Округ, Путь к файлу, Паттерны, Тип иска
        for row in reader:
            total += 1
            html_path = row["Путь к файлу"]
            if not html_path or not is_criminal_case(html_path):
                # Переводим тип иска на русский
                old_type = row.get("Тип иска", "unknown").strip().lower()
                row["Тип иска"] = TYPE_TRANSLATE.get(old_type, "неопределён")
                kept_rows.append(row)
            else:
                removed_count += 1
                print(f"Удалено уголовное дело: {row['ID']} - {html_path}")

    # Сохраняем результат
    with open(OUTPUT_CSV, "w", encoding="utf-8-sig", newline="") as outfile:
        writer = csv.DictWriter(outfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(kept_rows)

    print(f"\nОбработано записей: {total}")
    print(f"Удалено уголовных приговоров: {removed_count}")
    print(f"Оставлено гражданских/административных дел: {len(kept_rows)}")
    print(f"Результат сохранён в {OUTPUT_CSV}")

if __name__ == "__main__":
    main()