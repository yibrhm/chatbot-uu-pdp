"""
TAHAP 5: Router - satu chatbot, dua kemampuan
Router (LLM) membaca pertanyaan lalu memilih jalur:
  DOKUMEN  -> Advanced RAG   (isi UU PDP)
  DATA     -> SQL Agent      (angka dari database kasus)
  GABUNGAN -> keduanya, lalu jawabannya digabung

Jalankan: python chatbot.py
"""
import os

os.environ["TOKENIZERS_PARALLELISM"] = "false"

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langsmith import traceable  # LangSmith: mencatat tiap langkah

import rag_advanced      # kemampuan 1: tanya dokumen (Advanced RAG)
import sql_agent         # kemampuan 2: tanya database (SQL Agent)

# ---------- Pengaturan ----------
LLM_MODEL = "openai/gpt-oss-120b"
DEBUG = True  # True = tampilkan jalur yang dipilih router dan detail pencarian

load_dotenv()
llm = ChatGroq(model=LLM_MODEL, temperature=0)

# Matikan DEBUG bawaan di file lain supaya layar tidak ramai
rag_advanced.DEBUG = False
sql_agent.DEBUG = False


@traceable(name="router", run_type="chain")
def pilih_jalur(pertanyaan):
    """Router: LLM memilih DOKUMEN, DATA, atau GABUNGAN."""
    prompt = f"""Kamu adalah router untuk chatbot dengan dua sumber informasi:
1. DOKUMEN: isi Undang-Undang Pelindungan Data Pribadi (UU PDP): pasal, hak, kewajiban, sanksi, definisi, aturan hukum.
2. DATA: database kasus kebocoran data fiktif (tabel perusahaan dan kasus): jumlah kasus, jumlah data bocor, denda dalam juta rupiah, tahun, sektor, kota, status kasus.

Pilih jalur untuk pertanyaan pengguna. Jawab dengan SATU KATA saja:
- DOKUMEN  : kalau hanya butuh isi atau aturan UU
- DATA     : kalau hanya butuh angka, daftar, atau perhitungan dari database
- GABUNGAN : kalau butuh KEDUANYA (misalnya data kasus + aturan hukum atau dasar hukumnya)

Contoh:
Apa saja hak subjek data pribadi? -> DOKUMEN
Berapa denda maksimal untuk pemalsuan data? -> DOKUMEN
Perusahaan mana yang kebocorannya terbanyak di 2024? -> DATA
Berapa total denda yang sudah dibayar? -> DATA
Perusahaan mana yang kasusnya paling besar, dan apa dasar hukum pemberitahuan kebocoran? -> GABUNGAN

Pertanyaan: {pertanyaan}
Jalur:"""
    keluaran = llm.invoke(prompt).content.strip().upper()
    # Cari kata kunci (jaga-jaga kalau LLM menulis lebih dari satu kata)
    for jalur in ("GABUNGAN", "DATA", "DOKUMEN"):
        if jalur in keluaran:
            return jalur
    return "DOKUMEN"  # kalau ragu, pilih dokumen


def gabungkan(pertanyaan, jawaban_dokumen, jawaban_data):
    """Untuk jalur GABUNGAN: satukan dua jawaban jadi satu jawaban utuh."""
    prompt = f"""Kamu adalah asisten yang menjawab dalam Bahasa Indonesia.
Gabungkan dua informasi berikut menjadi SATU jawaban yang utuh untuk pertanyaan pengguna.
Jangan menambah fakta di luar dua informasi ini. Sebutkan sumbernya (Pasal UU, atau data kasus).

PERTANYAAN: {pertanyaan}

INFORMASI DARI DOKUMEN UU PDP:
{jawaban_dokumen}

INFORMASI DARI DATABASE KASUS:
{jawaban_data}

JAWABAN GABUNGAN:"""
    return llm.invoke(prompt).content


@traceable(name="chatbot_uu_pdp", run_type="chain")
def jawab(pertanyaan):
    """Fungsi utama. Mengembalikan dict supaya mudah dipakai Streamlit nanti."""
    jalur = pilih_jalur(pertanyaan)
    hasil = {"jalur": jalur, "jawaban": "", "halaman": [], "sql": []}

    if jalur == "DOKUMEN":
        hasil["jawaban"], hasil["halaman"] = rag_advanced.tanya(pertanyaan)

    elif jalur == "DATA":
        hasil["jawaban"], hasil["sql"] = sql_agent.tanya_data(pertanyaan)

    else:  # GABUNGAN
        jawaban_dok, hasil["halaman"] = rag_advanced.tanya(pertanyaan)
        jawaban_data, hasil["sql"] = sql_agent.tanya_data(pertanyaan)
        hasil["jawaban"] = gabungkan(pertanyaan, jawaban_dok, jawaban_data)

    return hasil


if __name__ == "__main__":
    print("\nSiap! Tanya tentang isi UU PDP atau data kasus. Ketik 'keluar' untuk berhenti.\n")
    while True:
        pertanyaan = input("Kamu: ").strip()
        if pertanyaan.lower() in ("keluar", "exit", "quit"):
            break
        if not pertanyaan:
            continue
        hasil = jawab(pertanyaan)
        if DEBUG:
            print(f"\n[DEBUG] Jalur dipilih router: {hasil['jalur']}")
            for sql in hasil["sql"]:
                print(f"[DEBUG] SQL: {sql}")
            if hasil["halaman"]:
                print(f"[DEBUG] Halaman dokumen: {hasil['halaman']}")
        print("\nBot:", hasil["jawaban"], "\n")
