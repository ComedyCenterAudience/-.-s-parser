import csv
import re
from bs4 import BeautifulSoup
from pathlib import Path

INPUT_CSV = "relevant_cases_only_general_schools.csv"   # измените на ваш файл
OUTPUT_CSV = "relevant_cases_parents_prosecutor.csv"    # результат
OVERWRITE = False   # если True, перезапишет исходный файл

# Паттерны для прокурора (как в filter_relevant_balanced.py)
PROSECUTOR_PATTERNS = [
    r"прокурор",
    r"в интересах неопределенного круга",
    r"заместитель прокурора",
    r"проверк[ау] показала",
]

# Паттерны для родителей / частных заявителей
PRIVATE_PATTERNS = [
    r"\bродител[ья]\b",
    r"\bмать\b",
    r"\bотец\b",
    r"\bзаконн(ый|ая)\s+представител[ья]\b",
    r"компенсаци[яю]\s+моральн(ого|ой)\s+вреда",
    r"\bмалолетн(его|ий)\s+ребенок",
    r"\bнесовершеннолетн(его|ий)",
    r"\bопекун\b",
    r"\bпопечитель\b",
]

def classify_combined(text_lower):
    has_prosecutor = any(re.search(p, text_lower) for p in PROSECUTOR_PATTERNS)
    has_private = any(re.search(p, text_lower) for p in PRIVATE_PATTERNS)
    
    if has_prosecutor and has_private:
        return "прокурор/родители"
    elif has_prosecutor:
        return "прокурор"
    elif has_private:
        return "частный"
    else:
        return "неопределён"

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
    # Определяем выходной файл
    output_path = INPUT_CSV if OVERWRITE else OUTPUT_CSV
    
    try:
        with open(INPUT_CSV, "r", encoding="utf-8-sig") as infile:
            reader = csv.DictReader(infile)
            fieldnames = reader.fieldnames
            rows = list(reader)
    except FileNotFoundError:
        print(f"Файл {INPUT_CSV} не найден. Проверьте имя.")
        return

    print(f"Загружено записей: {len(rows)}")

    updated_rows = []
    error_count = 0
    changed_count = 0

    for row in rows:
        html_path = row.get("Путь к файлу", "")
        if not html_path or not Path(html_path).exists():
            print(f"Файл не найден: {html_path}, тип иска не изменён")
            updated_rows.append(row)
            error_count += 1
            continue

        text = extract_text_from_html(html_path)
        if text is None:
            updated_rows.append(row)
            error_count += 1
            continue

        new_type = classify_combined(text)
        old_type = row.get("Тип иска", "")
        if new_type != old_type:
            changed_count += 1
            print(f"ID {row['ID']}: '{old_type}' → '{new_type}'")
        row["Тип иска"] = new_type
        updated_rows.append(row)

    # Сохраняем результат
    with open(output_path, "w", encoding="utf-8-sig", newline="") as outfile:
        writer = csv.DictWriter(outfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(updated_rows)

    print(f"\nОбработано: {len(rows)}")
    print(f"Изменено типов исков: {changed_count}")
    print(f"Ошибок при чтении: {error_count}")
    print(f"Результат сохранён в {output_path}")

if __name__ == "__main__":
    main()