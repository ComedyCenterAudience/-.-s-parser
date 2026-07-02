import csv
import re
from bs4 import BeautifulSoup
from pathlib import Path

INPUT_CSV = "relevant_cases_no_kindergarten.csv"
OUTPUT_CSV = "relevant_cases_only_general_schools.csv"

# Специализированные школы (не общеобразовательные) – ключевые слова в нижнем регистре
SPECIAL_SCHOOL_PATTERNS = [
    r"художественн(ая|ой|ую)\s+школ[аы]",
    r"музыкальн(ая|ой|ую)\s+школ[аы]",
    r"спортивн(ая|ой|ую)\s+школ[аы]",
    r"школ[аы]\s+искусств",
    r"хореографическ(ая|ой|ую)\s+школ[аы]",
    r"цирков(ая|ой|ую)\s+школ[аы]",
    r"кадетск(ая|ой|ую)\s+школ[аы]",
    r"военн(ая|ой|ую)\s+школ[аы]",
    r"школ[аы]-интернат",
    r"коррекционн(ая|ой|ую)\s+школ[аы]",
    r"специальн(ая|ой|ую)\s+школ[аы]",
    r"профессиональн(ая|ой|ую)\s+школ[аы]",
    r"школ[аы]-студи[яю]",
    r"дополнительн(ого|ое)\s+образования",
    r"\bмбдоу\b",          # детские сады (но они уже отфильтрованы, на всякий случай)
    r"\бдоу\b",
]

def has_special_school(text_lower):
    """Возвращает True, если текст содержит признаки специализированной (не общеобразовательной) школы."""
    return any(re.search(pat, text_lower) for pat in SPECIAL_SCHOOL_PATTERNS)

def extract_text_from_html(html_path):
    """Извлекает текст из HTML-файла."""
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
        print(f"Файл {INPUT_CSV} не найден. Сначала запустите filter_out_kindergarten.py")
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

        if has_special_school(text):
            removed_count += 1
            print(f"Удалено дело (специализированная школа): {row['ID']} - {html_path}")
        else:
            kept_rows.append(row)

    with open(OUTPUT_CSV, "w", encoding="utf-8-sig", newline="") as outfile:
        writer = csv.DictWriter(outfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(kept_rows)

    print(f"\nОбработано: {len(rows)}")
    print(f"Удалено (специализированные школы): {removed_count}")
    print(f"Ошибок при чтении: {error_count}")
    print(f"Оставлено (только общеобразовательные школы): {len(kept_rows)}")
    print(f"Результат сохранён в {OUTPUT_CSV}")

if __name__ == "__main__":
    main()