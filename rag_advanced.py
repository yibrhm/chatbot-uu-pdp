"""
TAHAP 3 (langkah 2): Hybrid Search + Reranking
Alur:
  Pertanyaan -> Hybrid Search (ambil 10 kandidat)
             -> Reranker (menilai ulang tiap kandidat, ambil 4 terbaik)
             -> LLM -> Jawaban

Jalankan: python rag_advanced.py
"""
import os
import re
import sys
from collections import Counter

os.environ["TOKENIZERS_PARALLELISM"] = "false"  # menghilangkan peringatan tokenizers

from dotenv import load_dotenv
from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document
from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings
from langsmith import traceable  # LangSmith: mencatat tiap langkah
from sentence_transformers import CrossEncoder

# ---------- Pengaturan ----------
DB_DIR = "chroma_db"
EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"  # sama dengan ingest.py
RERANK_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"  # reranker yang paham banyak bahasa
LLM_MODEL = "openai/gpt-oss-120b"
KANDIDAT = 20        # tiap cara mencari mengambil 20 kandidat
KANDIDAT_RERANK = 20 # berapa kandidat gabungan yang dinilai ulang
JUMLAH_CHUNK = 12    # akhirnya 12 chunk terbaik dikirim ke LLM (pertanyaan "apa saja" butuh banyak pasal)
MIN_CHUNK_BAB = 3    # kalau minimal 3 chunk terpilih berasal dari BAB yang sama -> ambil SELURUH BAB itu
BATAS_BAB = 16       # ...asalkan BAB itu tidak lebih dari 16 chunk (BAB yang sangat panjang tidak diambil utuh)
MAKS_PENJELASAN = 2  # potongan PENJELASAN (bagian akhir UU) dibatasi, supaya tidak memenuhi konteks
DEBUG = True         # True = tampilkan nilai reranker untuk belajar/cek. Matikan nanti: False
TULIS_ULANG = True   # True = pakai query rewriting. Ubah ke False untuk membandingkan hasilnya

load_dotenv()
if not os.getenv("GROQ_API_KEY"):
    print("GROQ_API_KEY tidak ditemukan. Cek file .env kamu.")
    sys.exit(1)

# ---------- Siapkan komponen ----------
print("Memuat database dan model (pertama kali mengunduh reranker, harap tunggu)...")
embeddings = HuggingFaceEmbeddings(model_name=EMBED_MODEL)
db = Chroma(persist_directory=DB_DIR, embedding_function=embeddings)
llm = ChatGroq(model=LLM_MODEL, temperature=0)
reranker = CrossEncoder(RERANK_MODEL, max_length=512)

data = db.get()
semua_chunk = [
    Document(page_content=teks, metadata=meta)
    for teks, meta in zip(data["documents"], data["metadatas"])
]


def pecah_kata(teks):
    return re.findall(r"\w+", teks.lower())


bm25 = BM25Retriever.from_documents(
    semua_chunk, preprocess_func=pecah_kata, k=KANDIDAT
)

# Kelompokkan chunk batang tubuh per BAB (sekali saat program mulai)
chunk_per_bab = {}
for d in semua_chunk:
    if d.metadata.get("bagian") == "batang tubuh":
        chunk_per_bab.setdefault(d.metadata.get("bab"), []).append(d)


@traceable(name="perluas_bab")
def perluas_bab(hasil):
    """Kalau banyak chunk terpilih berasal dari satu BAB, ambil seluruh BAB itu.
    Berguna untuk pertanyaan daftar seperti "apa saja hak ..." yang jawabannya tersebar di banyak pasal."""
    batang = [d for d in hasil if d.metadata.get("bagian") == "batang tubuh"]
    penjelasan = [d for d in hasil if d.metadata.get("bagian") == "penjelasan"][:MAKS_PENJELASAN]

    sudah_ada = {d.page_content for d in batang}
    jumlah_per_bab = Counter(d.metadata.get("bab") for d in batang)
    for bab, jumlah in jumlah_per_bab.items():
        isi_bab = chunk_per_bab.get(bab, [])
        if jumlah >= MIN_CHUNK_BAB and len(isi_bab) <= BATAS_BAB:
            for d in isi_bab:
                if d.page_content not in sudah_ada:
                    batang.append(d)
                    sudah_ada.add(d.page_content)
    return batang + penjelasan


@traceable(name="hybrid_search")
def hybrid_search(pertanyaan, k):
    hasil_vektor = db.similarity_search(pertanyaan, k=KANDIDAT)
    hasil_kata = bm25.invoke(pertanyaan)

    skor = {}
    for daftar in (hasil_vektor, hasil_kata):
        for peringkat, dokumen in enumerate(daftar):
            kunci = dokumen.page_content
            if kunci not in skor:
                skor[kunci] = [0.0, dokumen]
            skor[kunci][0] += 1 / (60 + peringkat + 1)

    urut = sorted(skor.values(), key=lambda x: x[0], reverse=True)
    return [dokumen for _, dokumen in urut[:k]]


@traceable(name="reranking")
def rerank(pertanyaan, kandidat, k):
    # Reranker membaca pertanyaan + tiap chunk BERSAMA-SAMA, lalu memberi nilai kecocokan.
    # Lebih teliti daripada pencarian awal, tapi lebih lambat, makanya hanya dipakai untuk 10 kandidat.
    pasangan = [(pertanyaan, d.page_content) for d in kandidat]
    nilai = reranker.predict(pasangan)
    urut = sorted(zip(nilai, kandidat), key=lambda x: x[0], reverse=True)
    if DEBUG:
        print("\n[DEBUG] Urutan setelah rerank (nilai | halaman | awal teks):")
        for n, d in urut:
            awal = d.page_content[:60].replace("\n", " ")
            print(f"  {n:7.3f} | hal {d.metadata.get('page', 0) + 1:>2} | {awal}")
    return [dokumen for _, dokumen in urut[:k]]


@traceable(name="query_rewriting")
def tulis_ulang(pertanyaan):
    # Query rewriting: LLM mengubah pertanyaan sehari-hari jadi kalimat pencarian
    # yang memakai istilah hukum seperti yang tertulis di pasal.
    prompt = f"""Ubah pertanyaan pengguna menjadi satu kalimat pencarian untuk dokumen
Undang-Undang Pelindungan Data Pribadi (UU PDP).
Pakai istilah yang mungkin tertulis di pasal, misalnya:
- "hak" -> "berhak"
- "denda" -> "pidana denda"
- "bocor" -> "kegagalan Pelindungan Data Pribadi"
- "dilaporkan" -> "pemberitahuan tertulis"
Tulis HANYA kalimat pencariannya, maksimal 25 kata, tanpa penjelasan.

Pertanyaan: {pertanyaan}
Kalimat pencarian:"""
    return llm.invoke(prompt).content.strip()


@traceable(name="advanced_rag")
def tanya(pertanyaan):
    # Langkah 0: tulis ulang pertanyaan (gabungan pertanyaan asli + versi hukum)
    kueri = pertanyaan
    if TULIS_ULANG:
        ulang = tulis_ulang(pertanyaan)
        kueri = f"{pertanyaan} {ulang}"
        if DEBUG:
            print(f"\n[DEBUG] Kalimat pencarian hasil tulis ulang: {ulang}")

    kandidat = hybrid_search(kueri, k=KANDIDAT_RERANK)  # tahap 1: cari luas
    if DEBUG:
        print("\n[DEBUG] Halaman kandidat dari hybrid search (urutan peringkat):")
        print("  ", [d.metadata.get("page", 0) + 1 for d in kandidat])
    hasil = rerank(kueri, kandidat, k=JUMLAH_CHUNK)     # tahap 2: pilih yang terbaik
    jumlah_awal = len(hasil)
    hasil = perluas_bab(hasil)                          # tahap 3: kalau satu BAB dominan, ambil utuh
    if DEBUG:
        pasal = sorted({d.metadata.get("pasal") for d in hasil if d.metadata.get("bagian") == "batang tubuh"})
        print(f"\n[DEBUG] Chunk dikirim ke LLM: {jumlah_awal} -> {len(hasil)} | Pasal: {pasal}")
    # Urutkan sesuai nomor Pasal (bukan sesuai nilai), supaya daftar di jawaban runtut.
    # Potongan PENJELASAN ditaruh paling belakang.
    hasil.sort(key=lambda d: (d.metadata.get("bagian") == "penjelasan", d.metadata.get("pasal", 0), d.metadata.get("page", 0)))

    konteks = "\n\n".join(
        f"[Halaman {d.metadata.get('page', 0) + 1}]\n{d.page_content}" for d in hasil
    )
    halaman = sorted({d.metadata.get("page", 0) + 1 for d in hasil})

    prompt = f"""Kamu adalah asisten hukum yang menjawab dalam Bahasa Indonesia.
Jawab pertanyaan HANYA berdasarkan konteks di bawah.
Jika jawabannya tidak ada di konteks, katakan: "Saya tidak menemukan jawabannya di dokumen."
Sebutkan nomor Pasal sumbernya (tertulis di awal tiap potongan konteks).
Jika pertanyaan meminta daftar (misalnya "apa saja"), sebutkan SEMUA butir yang ada di konteks, urut sesuai nomor Pasal.
Jawab singkat dan jelas.

KONTEKS:
{konteks}

PERTANYAAN: {pertanyaan}

JAWABAN:"""

    jawaban = llm.invoke(prompt).content
    return jawaban, halaman


# ---------- Loop tanya jawab ----------
# "if __name__ == '__main__'" artinya: loop ini HANYA jalan kalau file ini dijalankan langsung
# (python rag_advanced.py). Kalau file ini di-import oleh file lain (chatbot.py), loop tidak jalan.
if __name__ == "__main__":
    print("\nSiap! (Advanced RAG: Query Rewriting + Hybrid Search + Reranking) Ketik 'keluar' untuk berhenti.\n")
    while True:
        pertanyaan = input("Kamu: ").strip()
        if pertanyaan.lower() in ("keluar", "exit", "quit"):
            break
        if not pertanyaan:
            continue
        jawaban, halaman = tanya(pertanyaan)
        print("\nBot:", jawaban)
        print(f"(Chunk diambil dari halaman: {halaman})\n")
