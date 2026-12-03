"""
TAHAP 4: SQL Agent
Pengguna bertanya dengan bahasa biasa -> agent menulis SQL sendiri -> menjalankannya
di database kasus.db -> menjelaskan hasilnya.

Agent bekerja dalam putaran (loop):
  1. Lihat daftar tabel          (sql_db_list_tables)
  2. Lihat struktur tabel        (sql_db_schema)
  3. Tulis dan jalankan SQL      (sql_db_query)
  4. Kalau error, perbaiki SQL-nya dan coba lagi
  5. Jawab dalam bahasa Indonesia

Jalankan: python sql_agent.py
"""
import os
import sys

os.environ["TOKENIZERS_PARALLELISM"] = "false"

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain_community.utilities import SQLDatabase
from langchain_groq import ChatGroq

# ---------- Pengaturan ----------
DB_PATH = "data/kasus.db"
LLM_MODEL = "openai/gpt-oss-120b"
DEBUG = True  # True = tampilkan SQL yang dijalankan agent (bagus untuk belajar)

load_dotenv()
if not os.getenv("GROQ_API_KEY"):
    print("GROQ_API_KEY tidak ditemukan. Cek file .env kamu.")
    sys.exit(1)
if not os.path.exists(DB_PATH):
    print(f"{DB_PATH} tidak ditemukan. Jalankan dulu: python buat_database.py")
    sys.exit(1)

# ---------- Siapkan database (mode BACA SAJA, supaya aman) ----------
# mode=ro artinya read-only: agent tidak bisa mengubah atau menghapus data, walaupun mencoba.
db = SQLDatabase.from_uri(f"sqlite:///file:{DB_PATH}?mode=ro&uri=true")
llm = ChatGroq(model=LLM_MODEL, temperature=0)

# Toolkit = kumpulan "alat" yang boleh dipakai agent
toolkit = SQLDatabaseToolkit(db=db, llm=llm)
alat = [t for t in toolkit.get_tools() if t.name != "sql_db_query_checker"]  # checker dilewati agar hemat token

PETUNJUK = """Kamu adalah analis data yang menjawab dalam Bahasa Indonesia.
Database SQLite berisi data FIKTIF kasus kebocoran data pribadi di beberapa perusahaan.

Aturan kerja:
1. Selalu lihat daftar tabel dan struktur tabel (schema) lebih dulu sebelum menulis SQL.
2. Hanya boleh menulis query SELECT. Jangan pernah INSERT, UPDATE, DELETE, atau DROP.
3. Batasi hasil dengan LIMIT 20 kecuali pengguna meminta semuanya.
4. Kalau query error, baca pesan errornya, perbaiki, lalu coba lagi.
5. Satuan: kolom denda_juta dalam JUTA rupiah. Kolom jumlah_data_bocor dalam jumlah data (rekaman).
6. Jawab singkat dan jelas, sebutkan angka dan nama perusahaan yang relevan.
7. Jika pertanyaan tidak bisa dijawab dari database ini, katakan terus terang."""

agent = create_agent(llm, alat, system_prompt=PETUNJUK)


def tanya_data(pertanyaan):
    hasil = agent.invoke({"messages": [{"role": "user", "content": pertanyaan}]})
    pesan = hasil["messages"]

    # Kumpulkan SQL yang dijalankan agent (untuk ditampilkan)
    daftar_sql = []
    for p in pesan:
        for panggilan in getattr(p, "tool_calls", None) or []:
            if panggilan["name"] == "sql_db_query":
                daftar_sql.append(panggilan["args"].get("query", ""))

    return pesan[-1].content, daftar_sql


# ---------- Loop tanya jawab ----------
if __name__ == "__main__":
    print("\nSiap! (mode: SQL Agent) Tanya tentang data kasus. Ketik 'keluar' untuk berhenti.\n")
    while True:
        pertanyaan = input("Kamu: ").strip()
        if pertanyaan.lower() in ("keluar", "exit", "quit"):
            break
        if not pertanyaan:
            continue
        jawaban, daftar_sql = tanya_data(pertanyaan)
        if DEBUG:
            for sql in daftar_sql:
                print(f"\n[DEBUG] SQL yang dijalankan:\n  {sql}")
        print("\nBot:", jawaban, "\n")
