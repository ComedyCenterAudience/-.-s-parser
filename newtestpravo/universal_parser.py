import sys, os, re, json, time, base64
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from bs4 import BeautifulSoup

# --------------------- НАСТРОЙКИ ---------------------
BASE_URL = "https://xn--90afdbaav0bd1afy6eub5d.xn--p1ai"
DEFAULT_QUERY = "видеонаблюдение в школе"

# Определяем папку, где лежит программа (exe или скрипт)
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

print(f"DEBUG: BASE_DIR = {BASE_DIR}")   # временная проверка

DRIVER_PATH = os.path.join(BASE_DIR, "msedgedriver.exe")


DISTRICTS = {
    "Tsentralny_FO"          : "Центральный ФО",
    "Severo_Zapadny_FO"      : "Северо-Западный ФО",
    "Yuzhny_FO"              : "Южный ФО",
    "Privolzhsky_FO"         : "Приволжский ФО",
    "Uralsky_FO"             : "Уральский ФО",
    "Sibirsky_FO"            : "Сибирский ФО",
    "Dalnevostochny_FO"      : "Дальневосточный ФО",
    "Severo_Kavkazsky_FO"    : "Северо-Кавказский ФО",
    "Krymsky_FO"             : "Крымский ФО",
}

DELAY_BETWEEN_PAGES = 2.0
DELAY_BETWEEN_DOWNLOADS = 2.0
MAX_RETRIES = 3
RETRY_DELAY = 3
PAUSE_AFTER_CONSECUTIVE_FAILS = 15
# ------------------------------------------------------

def safe_get(driver, url, retries=MAX_RETRIES):
    for attempt in range(1, retries + 1):
        try:
            driver.get(url)
            return True
        except (TimeoutException, WebDriverException) as e:
            print(f"    Попытка {attempt} не удалась: {e}")
            if attempt < retries:
                time.sleep(RETRY_DELAY)
    return False

def select_district(driver, label_text):
    tree_lines = driver.find_elements(By.CSS_SELECTOR, "div.aciTreeLine")
    target_line = None
    for line in tree_lines:
        try:
            text_el = line.find_element(By.CSS_SELECTOR, ".aciTreeText")
            if text_el.text.strip() == label_text:
                target_line = line
                break
        except:
            continue
    if not target_line:
        raise Exception(f"Не найден узел дерева с текстом '{label_text}'")
    try:
        push_btn = target_line.find_element(By.CSS_SELECTOR, ".aciTreePush span")
        driver.execute_script("arguments[0].click();", push_btn)
        time.sleep(0.8)
    except:
        pass
    checks = target_line.find_elements(By.CSS_SELECTOR, ".aciTreeCheck")
    for cb in checks:
        try:
            if "aciTreeChecked" not in cb.get_attribute("class"):
                driver.execute_script("arguments[0].click();", cb)
                time.sleep(0.2)
        except:
            pass
    print(f"Выбраны все суды/регионы для: {label_text}")

def create_driver():
    options = Options()
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--ignore-certificate-errors")
    options.add_argument("--allow-insecure-localhost")
    prefs = {
        "profile.managed_default_content_settings.images": 2,
        "profile.managed_default_content_settings.stylesheets": 2,
        "profile.managed_default_content_settings.javascript": 1,
    }
    options.add_experimental_option("prefs", prefs)
    options.add_argument("--disable-features=msSmartScreenProtection")
    service = Service(DRIVER_PATH)
    driver = webdriver.Edge(service=service, options=options)
    driver.set_page_load_timeout(30)
    driver.implicitly_wait(10)
    return driver

def convert_single_case(driver, html_path, delete_html=False):
    """Конвертирует один HTML в PDF рядом с ним, опционально удаляя исходник."""
    pdf_path = os.path.splitext(html_path)[0] + ".pdf"
    try:
        driver.get("file:///" + html_path.replace("\\", "/"))
        time.sleep(0.5)
        pdf_data = driver.execute_cdp_cmd("Page.printToPDF", {
            "printBackground": True,
            "paperWidth": 8.27,
            "paperHeight": 11.69,
            "marginTop": 0.4,
            "marginBottom": 0.4,
            "marginLeft": 0.4,
            "marginRight": 0.4,
        })["data"]
        with open(pdf_path, "wb") as f:
            f.write(base64.b64decode(pdf_data))
        if delete_html:
            os.remove(html_path)
        return True
    except Exception as e:
        print(f"    Ошибка конвертации {html_path}: {e}")
        return False

def download_district(driver, selected_key, selected_label, query, max_pages=None,
                      convert_to_pdf=False, delete_html_after_pdf=False):
    output_dir = os.path.join(BASE_DIR, f"{selected_key}_Videonablyudenie_v_skole")
    case_ids_file = os.path.join(BASE_DIR, f"case_ids_{selected_key}.json")
    failed_file = os.path.join(BASE_DIR, f"failed_ids_{selected_key}.txt")
    os.makedirs(output_dir, exist_ok=True)

    if os.path.exists(case_ids_file):
        with open(case_ids_file, "r") as f:
            all_ids = json.load(f)
        print(f"Загружено {len(all_ids)} ID из {case_ids_file}")
    else:
        print("Файл с ID не найден, начинаю поиск с выбором округа...")
        safe_get(driver, BASE_URL)
        time.sleep(2)
        select_district(driver, selected_label)
        search_input = driver.find_element(By.NAME, "simpleSearch[content]")
        search_input.clear()
        search_input.send_keys(query)
        print("Введён запрос")
        submit_btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit'], input[type='submit']")
        submit_btn.click()
        print("Поиск отправлен, ждём результаты...")
        time.sleep(3)

        all_ids = []
        page_num = 1
        while True:
            # Ограничение по страницам
            if max_pages is not None and page_num > max_pages:
                print(f"Достигнуто ограничение в {max_pages} стр., останавливаю сбор.")
                break

            print(f"\nОбработка страницы {page_num}")
            try:
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CLASS_NAME, "case_quantity"))
                )
            except:
                pass
            time.sleep(1)
            soup = BeautifulSoup(driver.page_source, "lxml")
            links = soup.select("table.table-bordered a[href^='/']")
            new = []
            for a in links:
                href = a.get("href")
                if href and re.match(r"/\d+$", href):
                    cid = href.strip("/")
                    if cid not in all_ids:
                        all_ids.append(cid)
                        new.append(cid)
            print(f"  Найдено новых ID: {len(new)} (всего: {len(all_ids)})")

            try:
                next_link = driver.find_element(By.XPATH, "//ul[contains(@class, 'pagination')]//a[contains(text(), '»')]")
                next_url = next_link.get_attribute("href")
                if next_url:
                    safe_get(driver, next_url)
                    page_num += 1
                    time.sleep(DELAY_BETWEEN_PAGES)
                else:
                    break
            except:
                print("  Пагинация завершена.")
                break
        with open(case_ids_file, "w") as f:
            json.dump(all_ids, f)
        print(f"Собрано {len(all_ids)} ID, сохранено в {case_ids_file}")

    if not all_ids:
        print("Нет ID для обработки.")
        return

    existing = set(os.listdir(output_dir))
    remaining = [cid for cid in all_ids if f"{cid}.html" not in existing]
    print(f"Уже скачано: {len(all_ids) - len(remaining)}; осталось: {len(remaining)}")
    if not remaining:
        print("Всё уже загружено!")
        return

    print("Начинаю загрузку решений...")
    downloaded = 0
    fails_in_row = 0
    failed_ids = []
    for i, cid in enumerate(remaining, 1):
        url = f"{BASE_URL}/{cid}"
        print(f"[{i}/{len(remaining)}] {url}")
        if safe_get(driver, url):
            try:
                WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "table.table-bordered"))
                )
            except:
                pass
            html_path = os.path.join(output_dir, f"{cid}.html")
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(driver.page_source)
            downloaded += 1
            fails_in_row = 0
            print("    Сохранён", end="")
            if convert_to_pdf:
                print(" → конвертация...", end="")
                success = convert_single_case(driver, html_path, delete_html=delete_html_after_pdf)
                if success:
                    print(" PDF готов", end="")
                else:
                    print(" ошибка конвертации", end="")
            print()
        else:
            failed_ids.append(cid)
            fails_in_row += 1
            print(f"    *** Ошибка загрузки после {MAX_RETRIES} попыток ***")
            if fails_in_row >= 3:
                print(f"    Слишком много ошибок подряд, пауза {PAUSE_AFTER_CONSECUTIVE_FAILS} сек...")
                time.sleep(PAUSE_AFTER_CONSECUTIVE_FAILS)
                fails_in_row = 0
        time.sleep(DELAY_BETWEEN_DOWNLOADS)

    if failed_ids:
        with open(failed_file, "w") as f:
            for fid in failed_ids:
                f.write(fid + "\n")
        print(f"Неудачные ID сохранены в {failed_file} ({len(failed_ids)} шт.)")
    print(f"Готово. За сессию скачано: {downloaded} файлов.")

# =============== ГЛАВНОЕ МЕНЮ ===============
def main():
    print("=== Универсальный парсер судебных решений ===")
    query = input(f"Введите поисковый запрос (Enter для '{DEFAULT_QUERY}'): ").strip()
    if not query:
        query = DEFAULT_QUERY
    print(f"Будет использован запрос: '{query}'")

    print("\nВыберите режим федерального округа:")
    print("1. Один округ")
    print("2. Все округа (9 штук)")
    mode_choice = input("Ваш выбор (1/2): ").strip()
    if mode_choice == "1":
        print("\nДоступные округа:")
        keys = list(DISTRICTS.keys())
        labels = list(DISTRICTS.values())
        for i, (k, v) in enumerate(DISTRICTS.items(), 1):
            print(f"  {i}. {v}")
        try:
            idx = int(input("Введите номер округа: ").strip()) - 1
            if not 0 <= idx < len(keys):
                raise ValueError
        except:
            print("Некорректный номер. Выход.")
            return
        selected_keys = [keys[idx]]
        selected_labels = [labels[idx]]
    elif mode_choice == "2":
        selected_keys = list(DISTRICTS.keys())
        selected_labels = list(DISTRICTS.values())
    else:
        print("Неверный выбор. Выход.")
        return

    # ----- Ограничение страниц -----
    pages_input = input("\nСколько страниц результатов обработать? (Enter - все страницы): ").strip()
    if pages_input == "":
        max_pages = None
    else:
        try:
            max_pages = int(pages_input)
            if max_pages <= 0:
                raise ValueError
        except:
            print("Некорректное число, будет использовано значение по умолчанию (все страницы).")
            max_pages = None

    # ----- Режим конвертации -----
    print("\nВыберите режим обработки HTML-файлов:")
    print("1. Оставить только HTML (без конвертации в PDF)")
    print("2. Сразу конвертировать в PDF и УДАЛИТЬ исходный HTML")
    print("3. Сразу конвертировать в PDF, но СОХРАНИТЬ HTML")
    convert_choice = input("Ваш выбор (1/2/3): ").strip()
    if convert_choice == "1":
        convert_to_pdf = False
        delete_html_after_pdf = False
    elif convert_choice == "2":
        convert_to_pdf = True
        delete_html_after_pdf = True
    elif convert_choice == "3":
        convert_to_pdf = True
        delete_html_after_pdf = False
    else:
        print("Неверный выбор. Будет оставлен только HTML.")
        convert_to_pdf = False
        delete_html_after_pdf = False

    # ----- Загрузка -----
    driver = create_driver()
    try:
        for key, label in zip(selected_keys, selected_labels):
            print(f"\n=== Обработка округа: {label} ===")
            download_district(driver, key, label, query, max_pages,
                              convert_to_pdf, delete_html_after_pdf)
    finally:
        driver.quit()

    print("\nВсе операции завершены.")

if __name__ == "__main__":
    main()