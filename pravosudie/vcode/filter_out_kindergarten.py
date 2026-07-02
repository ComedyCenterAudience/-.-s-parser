import csv
import re
from bs4 import BeautifulSoup
from pathlib import Path

INPUT_CSV = "relevant_cases_balanced.csv"
OUTPUT_CSV = "relevant_cases_no_kindergarten.csv"

# Ключевые слова для детского сада (в нижнем регистре)
KINDERGARTEN_PATTERNS = [
    r"детский\s+сад",
    r"детсад",
    r"дошкольн(ое|ый|ая|ого)",
    r"\bдоу\b",
    r"\bмдоу\b",
    r"\bмдоау\b",
    r"\bд/с\b",
    r"ясли",
    r"детский\s+садик",
    r"дошкольное\s+образовательное\s+учреждение",
]

def has_kindergarten(text_lower):
    """Возвращает True, если текст содержит признаки детского сада."""
    return any(re.search(pat, text_lower) for pat in KINDERGARTEN_PATTERNS)

def extract_text_from_html(html_path):
    """Извлекает текст из HTML-файла."""
    try:
        with open(html_path, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f, "lxml")
        # Удаляем скрипты и стили
        for tag in soup(["script", "style", "header", "footer", "nav"]):
            tag.decompose()
        return soup.get_text(separator=" ").lower()
    except Exception as e:
        print(f"Ошибка чтения {html_path}: {e}")
        return None

def main():
    # Чтение исходного CSV
    try:
        with open(INPUT_CSV, "r", encoding="utf-8-sig") as infile:
            reader = csv.DictReader(infile)
            fieldnames = reader.fieldnames
            rows = list(reader)
    except FileNotFoundError:
        print(f"Файл {INPUT_CSV} не найден. Сначала запустите filter_relevant_balanced.py")
        return

    print(f"Загружено записей: {len(rows)}")

    kept_rows = []
    removed_count = 0
    error_count = 0

    for row in rows:
        html_path = row.get("Путь к файлу", "")
        if not html_path or not Path(html_path).exists():
            print(f"Файл не найден: {html_path}, пропускаем")
            error_count += 1
            continue

        text = extract_text_from_html(html_path)
        if text is None:
            error_count += 1
            continue

        if has_kindergarten(text):
            removed_count += 1
            print(f"Удалено дело (детский сад): {row['ID']} - {html_path}")
        else:
            kept_rows.append(row)

    # Сохраняем результат
    with open(OUTPUT_CSV, "w", encoding="utf-8-sig", newline="") as outfile:
        writer = csv.DictWriter(outfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(kept_rows)

    print(f"\nОбработано: {len(rows)}")
    print(f"Удалено (детский сад): {removed_count}")
    print(f"Ошибок при чтении: {error_count}")
    print(f"Оставлено (только школы): {len(kept_rows)}")
    print(f"Результат сохранён в {OUTPUT_CSV}")

if __name__ == "__main__":
    main()