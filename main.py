"""
Flexible Web Scraper
====================
Scrape data dari website apapun dengan selector CSS yang bisa dikonfigurasi.
Hasil otomatis disimpan ke file CSV.

Cara pakai:
  python scraper.py          -> jalankan, lalu ikuti panduan input
  python scraper.py 5        -> jalankan, lalu ikuti panduan input (max 5 halaman)
"""

import requests
from bs4 import BeautifulSoup
import csv
import time
import sys
import os


# ─────────────────────────────────────────────
# FUNGSI HELPER
# ─────────────────────────────────────────────

def get_page(url):
    """Mengambil konten HTML dari URL. Mengembalikan BeautifulSoup atau None."""
    headers = {"User-Agent": "Mozilla/5.0 (compatible; PythonScraper/1.0)"}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        return BeautifulSoup(response.text, "html.parser")
    except requests.RequestException as e:
        print(f"[ERROR] Gagal mengambil: {url}")
        print(f"        Detail: {e}")
        return None


def extract_field(element, selector, attr):
    """
    Mengambil nilai satu field dari sebuah elemen HTML.

    Parameters
    ----------
    element  : Tag      -> elemen induk (satu item)
    selector : str      -> CSS selector untuk field (boleh None = pakai element langsung)
    attr     : str|None -> nama atribut HTML; None berarti ambil teks

    Returns
    -------
    str : nilai field, atau "N/A" jika tidak ditemukan
    """
    target = element.select_one(selector) if selector else element
    if target is None:
        return "N/A"
    if attr:
        return target.get(attr, "N/A").strip()
    return target.get_text(strip=True)


def parse_items(soup, config):
    """Mengambil semua item dari satu halaman berdasarkan config."""
    rows  = []
    items = soup.select(config["item_selector"])

    if not items:
        print(f"[WARN] Tidak ada item ditemukan dengan selector: '{config['item_selector']}'")

    for item in items:
        row = {}
        for field in config["fields"]:
            value = extract_field(item, field["selector"], field.get("attr"))

            # Perbaikan link relatif otomatis
            if field.get("attr") == "href" and value not in ("N/A", ""):
                value = value.replace("../", "")
                if not value.startswith("http"):
                    value = config["base_url"].rstrip("/") + "/" + value.lstrip("/")

            row[field["name"]] = value
        rows.append(row)

    return rows


def get_next_url(soup, config):
    """Mendapatkan URL halaman berikutnya, atau None jika sudah habis."""
    if not config.get("next_selector"):
        return None
    tag = soup.select_one(config["next_selector"])
    if not tag:
        return None
    href = tag.get("href", "").replace("../", "")
    if href.startswith("http"):
        return href
    return config["base_url"].rstrip("/") + "/" + href.lstrip("/")


def save_to_csv(data, filename, fieldnames):
    """Menyimpan list of dict ke file CSV."""
    if not data:
        print("[INFO] Tidak ada data yang disimpan.")
        return

    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(data)

    print()
    print("=" * 50)
    print("SELESAI")
    print("=" * 50)
    print(f"File   : {os.path.abspath(filename)}")
    print(f"Total  : {len(data)} item")
    print("=" * 50)


# ─────────────────────────────────────────────
# INPUT INTERAKTIF
# ─────────────────────────────────────────────

def input_required(prompt):
    """Input yang wajib diisi, tidak boleh kosong."""
    while True:
        value = input(f"{prompt}: ").strip()
        if value:
            return value
        print("[!] Tidak boleh kosong, silakan isi ulang.")


def input_optional(prompt, default):
    """Input opsional dengan nilai fallback jika dikosongkan."""
    value = input(f"{prompt} [{default}]: ").strip()
    return value if value else default


def build_config():
    """Membangun konfigurasi scraper sepenuhnya dari input pengguna."""
    print()
    print("=" * 50)
    print("KONFIGURASI SCRAPER")
    print("=" * 50)
    print("Tanda [default] berarti tekan Enter untuk memakai nilai itu.")
    print("Tanda (*) berarti wajib diisi.")
    print()

    # URL
    base_url = input_required(
        "(*) Base URL halaman daftar\n    contoh: https://example.com/products"
    )
    base_url = base_url.rstrip("/")

    start_path = input_optional(
        "    Path halaman pertama\n    contoh: /page-1.html  (kosong = langsung dari base URL)",
        "/"
    )
    if not start_path.startswith("/"):
        start_path = "/" + start_path

    # Selector item dan navigasi
    print()
    item_sel = input_required(
        "(*) CSS selector untuk setiap item\n"
        "    contoh: article.product_pod  |  div.item  |  tr.row"
    )

    next_sel = input(
        "    CSS selector tombol halaman berikutnya (kosong = single page)\n"
        "    contoh: li.next > a  |  a.pagination-next\n"
        "    : "
    ).strip() or None

    # Output
    print()
    output_file = input_optional("    Nama file output CSV", "hasil_scraping.csv")

    delay = input_optional("    Jeda antar halaman (detik)", "0.5")
    try:
        delay = float(delay)
    except ValueError:
        delay = 0.5

    # Definisi field
    print()
    print("-" * 50)
    print("DEFINISI KOLOM / FIELD")
    print("-" * 50)
    print("Untuk setiap kolom CSV yang ingin diambil, masukkan:")
    print("  - Nama kolom")
    print("  - CSS selector elemen (relatif terhadap satu item)")
    print("  - Atribut HTML yang diambil (contoh: href, src, title)")
    print("    Kosongkan atribut jika ingin mengambil teks elemen.")
    print("Ketik 'selesai' setelah semua kolom terdefinisi.")
    print()

    fields = []
    while True:
        col_name = input("Nama kolom (atau 'selesai'): ").strip()

        if col_name.lower() == "selesai":
            if not fields:
                print("[!] Minimal satu kolom harus didefinisikan.")
                continue
            break

        if not col_name:
            continue

        sel  = input_required(f"  (*) Selector untuk '{col_name}'")
        attr = input(f"      Atribut HTML (kosong = ambil teks): ").strip() or None

        fields.append({"name": col_name, "selector": sel, "attr": attr})
        print(f"  -> Kolom '{col_name}' berhasil ditambahkan.")
        print()

    return {
        "base_url"      : base_url,
        "start_path"    : start_path,
        "item_selector" : item_sel,
        "next_selector" : next_sel,
        "fields"        : fields,
        "output_file"   : output_file,
        "delay_seconds" : delay,
    }


# ─────────────────────────────────────────────
# SCRAPING UTAMA
# ─────────────────────────────────────────────

def scrape(config, max_pages=None):
    """Menjalankan proses scraping berdasarkan config."""
    all_data    = []
    current_url = config["base_url"] + config["start_path"]
    page_num    = 1
    fieldnames  = [f["name"] for f in config["fields"]]

    print()
    print("=" * 50)
    print("MULAI SCRAPING")
    print("=" * 50)
    print(f"URL awal   : {current_url}")
    print(f"Kolom      : {', '.join(fieldnames)}")
    print(f"Max halaman: {'semua' if not max_pages else max_pages}")
    print("=" * 50)

    while current_url:
        if max_pages and page_num > max_pages:
            print(f"[INFO] Batas halaman tercapai ({max_pages}).")
            break

        print(f"[Halaman {page_num}] {current_url}")
        soup = get_page(current_url)

        if soup is None:
            print("[ERROR] Berhenti karena gagal mengambil halaman.")
            break

        items = parse_items(soup, config)
        all_data.extend(items)
        print(f"           -> {len(items)} item ditemukan (total: {len(all_data)})")

        current_url = get_next_url(soup, config)
        page_num   += 1

        if current_url:
            time.sleep(config.get("delay_seconds", 0.5))

    save_to_csv(all_data, config["output_file"], fieldnames)
    return all_data


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────

if __name__ == "__main__":
    """
    Argumen command line (opsional):
      python scraper.py      -> tanya max halaman di akhir konfigurasi
      python scraper.py 5    -> langsung set max 5 halaman
    """
    cli_max = None
    if len(sys.argv) > 1:
        if sys.argv[1].isdigit():
            cli_max = int(sys.argv[1])
        else:
            print(f"[WARN] Argumen '{sys.argv[1]}' diabaikan. Gunakan angka untuk max halaman.")

    config = build_config()

    if cli_max is not None:
        max_pages = cli_max
    else:
        mp_input  = input("\nMaks halaman? (kosong = semua halaman): ").strip()
        max_pages = int(mp_input) if mp_input.isdigit() else None

    scrape(config, max_pages)