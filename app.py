"""
TAHAP 6: Tampilan chat dengan Streamlit
Fitur: sidebar (petunjuk, pencarian, percakapan disematkan, riwayat), percakapan baru, hapus percakapan.
Jalankan: streamlit run app.py
"""
import json
import os
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st

# ---------- Pengaturan ----------
# True  = riwayat disimpan di file data/riwayat.json (tetap ada saat halaman dimuat ulang).
# False = riwayat hanya di memori (hilang saat halaman ditutup). Pakai False saat aplikasi
#         dipasang di internet, supaya pengunjung tidak melihat riwayat satu sama lain.
SIMPAN_KE_FILE = False
ARSIP = Path(__file__).parent / "data" / "riwayat.json"

CONTOH = [
    "Apa saja hak subjek data pribadi?",
    "Perusahaan mana yang kebocorannya terbanyak di 2024?",
    "Perusahaan mana yang denda terbesar, dan apa kewajiban perusahaan saat data bocor menurut UU?",
]

st.set_page_config(
    page_title="Asisten UU PDP",
    page_icon="⚖️",
    layout="centered",
    initial_sidebar_state="auto",  # terbuka di komputer, tertutup di HP
)

# ---------- Gaya tampilan (CSS) ----------
# Palet: putih, tinta biru-gelap, abu-abu lembut, satu warna aksen biru, merah hanya untuk hapus.
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=Source+Serif+4:wght@500;600&display=swap');

:root {
  --ink: #0F172A;
  --muted: #64748B;
  --line: #E5E9F0;
  --surface: #F6F8FB;
  --blue: #1D4ED8;
  --blue-soft: #E6EDFB;
  --danger: #B42318;
}

/* Sembunyikan elemen bawaan Streamlit (tombol buka sidebar tetap ada) */
#MainMenu, footer,
[data-testid="stToolbarActions"], [data-testid="stMainMenu"], [data-testid="stAppDeployButton"],
[data-testid="stDecoration"], [data-testid="stStatusWidget"] {
  display: none !important;
}
header[data-testid="stHeader"] { background: transparent; }

/* Lebar kolom dan jarak */
.block-container, [data-testid="stMainBlockContainer"] {
  max-width: 720px;
  padding-top: 3.5rem;
  padding-bottom: 2rem;
}
@media (max-width: 640px) {
  .block-container, [data-testid="stMainBlockContainer"] {
    padding-top: 4.5rem !important;
    padding-left: 1.25rem !important;
    padding-right: 1.25rem !important;
  }
}

/* Huruf */
.stApp, .stMarkdown, .stMarkdown p, .stMarkdown li, .stMarkdown span,
.stButton button, .stButton button p,
[data-testid="stChatInput"] textarea,
[data-testid="stTextInput"] input,
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p,
[data-testid="stExpander"] summary p,
[data-testid="stPopover"] button, [data-testid="stPopoverBody"] {
  font-family: 'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif;
}
.stApp { background: #FFFFFF; color: var(--ink); }
.stMarkdown p, .stMarkdown li { font-size: 1rem; line-height: 1.65; color: var(--ink); }

/* Judul percakapan */
.stApp .judul {
  font-family: 'Source Serif 4', Georgia, 'Times New Roman', serif;
  font-size: 1.2rem;
  font-weight: 600;
  letter-spacing: -0.01em;
  line-height: 1.3;
  color: var(--ink);
  margin: 0;
  padding: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.stApp .label-kecil { color: var(--muted); font-size: .8rem; margin: 1.1rem 0 .25rem 0; }
.stApp .merek { font-weight: 600; font-size: 1rem; color: var(--ink); margin: 0 0 .75rem 0; }
.stApp .kosong { color: var(--muted); font-size: .875rem; margin: .25rem 0; }

/* ---------- Sidebar ---------- */
[data-testid="stSidebar"] { background: var(--surface); border-right: 1px solid var(--line); }
[data-testid="stSidebarContent"] { padding-top: 1rem; }
[data-testid="stSidebarHeader"] { padding-bottom: 0; }
[data-testid="stSidebar"] .stMarkdown p, [data-testid="stSidebar"] .stMarkdown li { font-size: .875rem; line-height: 1.55; }

.st-key-baru button {
  background: #FFFFFF;
  border: 1px solid var(--line);
  border-radius: 10px;
  box-shadow: none;
  color: var(--ink);
  justify-content: flex-start;
  min-height: 0;
  padding: .5rem .75rem;
}
.st-key-baru button:hover { border-color: var(--blue); color: var(--blue); background: #FFFFFF; }

/* Kotak pencarian */
.st-key-cari { margin-top: .6rem; }
.st-key-cari [data-baseweb="input"], .st-key-cari [data-baseweb="base-input"] {
  background: #FFFFFF;
  border-radius: 10px;
}
.st-key-cari [data-baseweb="input"] { border: 1px solid var(--line); }
.st-key-cari [data-baseweb="input"]:focus-within { border-color: var(--blue); }
.st-key-cari input { font-size: .9rem; color: var(--ink); }

/* Baris riwayat */
[class*="st-key-item_"] [data-testid="stBaseButton-secondary"],
[class*="st-key-aktif_"] [data-testid="stBaseButton-secondary"] {
  background: transparent;
  border: 0;
  border-radius: 8px;
  box-shadow: none;
  color: var(--ink);
  justify-content: flex-start;
  min-height: 0;
  padding: .45rem .6rem;
}
[class*="st-key-item_"] [data-testid="stBaseButton-secondary"] p,
[class*="st-key-aktif_"] [data-testid="stBaseButton-secondary"] p { text-align: left; font-size: .9rem; width: 100%; }
[class*="st-key-item_"] [data-testid="stBaseButton-secondary"]:hover { background: #ECF0F6; }
[class*="st-key-aktif_"] [data-testid="stBaseButton-secondary"] { background: var(--blue-soft); color: var(--blue); font-weight: 500; }

/* Tombol ⋯ */
[class*="st-key-item_"] [data-testid="stPopover"] button,
[class*="st-key-aktif_"] [data-testid="stPopover"] button {
  background: transparent; border: 0; box-shadow: none; color: var(--muted);
  min-height: 0; padding: .35rem .4rem; opacity: .55;
}
[class*="st-key-item_"]:hover [data-testid="stPopover"] button,
[class*="st-key-aktif_"] [data-testid="stPopover"] button { opacity: 1; }
[class*="st-key-item_"] [data-testid="stPopover"] button:hover,
[class*="st-key-aktif_"] [data-testid="stPopover"] button:hover { background: #ECF0F6; color: var(--ink); }
[class*="st-key-item_"] [data-testid="stPopoverButton"] > div > div[aria-hidden="true"],
[class*="st-key-aktif_"] [data-testid="stPopoverButton"] > div > div[aria-hidden="true"] { display: none; }
[class*="st-key-item_"] [data-testid="stHorizontalBlock"],
[class*="st-key-aktif_"] [data-testid="stHorizontalBlock"] { gap: .15rem; align-items: center; }

/* Menu di dalam ⋯ */
[class*="st-key-sematkan_"] button {
  background: #FFFFFF; border: 1px solid var(--line); border-radius: 8px; box-shadow: none;
  color: var(--ink); justify-content: flex-start;
}
[class*="st-key-sematkan_"] button:hover { border-color: var(--blue); color: var(--blue); }
[class*="st-key-konfirmasi_"] button {
  background: var(--danger); border: 0; color: #FFFFFF; border-radius: 8px; box-shadow: none;
  justify-content: flex-start;
}
[class*="st-key-konfirmasi_"] button:hover { background: #8E1B12; color: #FFFFFF; }
[class*="st-key-konfirmasi_"] button p { color: #FFFFFF; }

/* Tombol hapus di atas percakapan */
.st-key-hapus_atas [data-testid="stPopover"] button {
  background: transparent; border: 1px solid var(--line); border-radius: 8px; box-shadow: none;
  color: var(--muted); font-size: .85rem; min-height: 0; padding: .3rem .7rem;
}
.st-key-hapus_atas [data-testid="stPopover"] button:hover { color: var(--danger); border-color: var(--danger); }

/* Petunjuk penggunaan di sidebar */
[data-testid="stSidebar"] [data-testid="stExpander"] details { border: 0; background: transparent; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary { padding: .25rem 0; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary p { font-size: .8rem; color: var(--muted); }
[data-testid="stSidebar"] [data-testid="stExpanderDetails"] { padding: .25rem 0 0 0; }
.st-key-contoh button {
  background: transparent;
  border: 0;
  border-bottom: 1px solid var(--line);
  border-radius: 0;
  box-shadow: none;
  justify-content: flex-start;
  padding: .6rem 0;
  min-height: 0;
  color: var(--ink);
}
.st-key-contoh button > div,
.st-key-contoh button span,
.st-key-contoh button [data-testid="stMarkdownContainer"] { width: 100%; justify-content: flex-start; }
.st-key-contoh button p { text-align: left; font-size: .85rem; width: 100%; line-height: 1.4; }
.st-key-contoh button:hover { color: var(--blue); border-bottom-color: var(--blue); background: transparent; }
.st-key-contoh button:focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; }
.st-key-contoh > div { gap: 0; }

/* ---------- Pesan ---------- */
[data-testid="stChatMessage"] { background: transparent; padding: .6rem 0; gap: 0; }
[data-testid^="stChatMessageAvatar"] { display: none !important; }
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
  background: var(--surface);
  border-radius: 12px;
  padding: .85rem 1.1rem;
  margin: .6rem 0;
}

/* Sumber jawaban */
[data-testid="stCaptionContainer"] p { color: var(--muted); font-size: .85rem; }
[data-testid="stMain"] [data-testid="stExpander"] details { border: 1px solid var(--line); border-radius: 10px; background: #FFFFFF; }
[data-testid="stMain"] [data-testid="stExpander"] summary p { font-size: .875rem; color: var(--muted); }
[data-testid="stCode"] pre, [data-testid="stCode"] code { white-space: pre-wrap !important; word-break: break-word; }
[data-testid="stCode"] pre { padding-right: 3rem !important; }

/* Kotak ketik */
[data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] { background: #FFFFFF; }
[data-testid="stChatInput"] {
  background: #FFFFFF;
  border: 1px solid var(--line);
  border-radius: 12px;
  box-shadow: none;
}
[data-testid="stChatInput"]:focus-within { border-color: var(--blue); }
[data-testid="stChatInput"] textarea { color: var(--ink); font-size: 1rem; }
</style>
""",
    unsafe_allow_html=True,
)


# ---------- Penyimpanan riwayat ----------
def muat_riwayat():
    """Baca riwayat dari file. Kalau belum ada atau rusak, mulai dari kosong."""
    if not SIMPAN_KE_FILE:
        return []
    try:
        return json.loads(ARSIP.read_text(encoding="utf-8")).get("percakapan", [])
    except (FileNotFoundError, ValueError, OSError):
        return []


def simpan_riwayat():
    """Tulis riwayat ke file. Ditulis ke file sementara dulu, supaya file utama tidak rusak kalau gagal di tengah."""
    if not SIMPAN_KE_FILE:
        return
    try:
        ARSIP.parent.mkdir(exist_ok=True)
        sementara = ARSIP.with_suffix(".tmp")
        sementara.write_text(
            json.dumps({"percakapan": st.session_state["percakapan"]}, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )
        os.replace(sementara, ARSIP)
    except OSError:
        pass  # kalau gagal menyimpan, aplikasi tetap jalan


def sekarang():
    return datetime.now().isoformat(timespec="seconds")


def cari_percakapan(id_):
    return next((p for p in st.session_state["percakapan"] if p["id"] == id_), None)


def buat_percakapan(pertanyaan):
    judul = pertanyaan.strip().replace("\n", " ")
    p = {
        "id": uuid.uuid4().hex[:10],
        "judul": judul if len(judul) <= 60 else judul[:59] + "…",
        "dibuat": sekarang(),
        "diubah": sekarang(),
        "disematkan": False,
        "pesan": [],
    }
    st.session_state["percakapan"].append(p)
    st.session_state["aktif"] = p["id"]
    return p


def cocok_pencarian(p, kata):
    """True kalau kata ada di judul atau di salah satu pesan percakapan."""
    kata = kata.strip().lower()
    if not kata:
        return True
    if kata in p["judul"].lower():
        return True
    return any(kata in m["isi"].lower() for m in p["pesan"])


# ---------- Aksi tombol (callback) ----------
def aksi_baru():
    st.session_state["aktif"] = None


def aksi_buka(id_):
    st.session_state["aktif"] = id_


def aksi_hapus(id_):
    st.session_state["percakapan"] = [p for p in st.session_state["percakapan"] if p["id"] != id_]
    if st.session_state["aktif"] == id_:
        st.session_state["aktif"] = None
    simpan_riwayat()


def aksi_sematkan(id_):
    p = cari_percakapan(id_)
    if p is not None:
        p["disematkan"] = not p.get("disematkan", False)
        simpan_riwayat()


def aksi_contoh(teks):
    st.session_state["menunggu"] = teks


# ---------- Model chatbot (dimuat sekali) ----------
@st.cache_resource(show_spinner="Memuat model, pertama kali agak lama.")
def muat_chatbot():
    import chatbot

    chatbot.DEBUG = False
    return chatbot


def teks_sumber(meta):
    """Satu kalimat singkat tentang asal jawaban."""
    halaman = ", ".join(str(h) for h in meta["halaman"])
    dokumen = f"Dokumen UU PDP, halaman {halaman}" if meta["halaman"] else "Dokumen UU PDP"
    if meta["jalur"] == "DOKUMEN":
        return f"Sumber: {dokumen}"
    if meta["jalur"] == "DATA":
        return "Sumber: database kasus"
    return f"Sumber: {dokumen}; database kasus"


def tampilkan_sumber(meta):
    st.caption(teks_sumber(meta))
    if meta["sql"]:
        with st.expander("Lihat query SQL"):
            for sql in meta["sql"]:
                st.code(sql, language="sql")


def judul_pendek(judul, panjang=32):
    return judul if len(judul) <= panjang else judul[: panjang - 1] + "…"


def baris_riwayat(p, aktif):
    """Satu baris di sidebar: judul (klik untuk buka) dan menu ⋯ (sematkan, hapus)."""
    awalan = "aktif" if aktif and p["id"] == aktif["id"] else "item"
    sematan = p.get("disematkan", False)
    with st.container(key=f"{awalan}_{p['id']}"):
        kiri, kanan = st.columns([6, 1], vertical_alignment="center")
        with kiri:
            st.button(
                judul_pendek(p["judul"]),
                key=f"buka_{p['id']}",
                icon=":material/push_pin:" if sematan else None,
                on_click=aksi_buka,
                args=(p["id"],),
                use_container_width=True,
            )
        with kanan:
            with st.popover("", icon=":material/more_horiz:", use_container_width=True):
                with st.container(key=f"sematkan_{p['id']}"):
                    st.button(
                        "Lepas sematan" if sematan else "Sematkan",
                        key=f"pin_{p['id']}",
                        icon=":material/keep_off:" if sematan else ":material/push_pin:",
                        on_click=aksi_sematkan,
                        args=(p["id"],),
                        use_container_width=True,
                    )
                with st.container(key=f"konfirmasi_{p['id']}"):
                    st.button(
                        "Hapus percakapan",
                        key=f"hapus_{p['id']}",
                        icon=":material/delete:",
                        on_click=aksi_hapus,
                        args=(p["id"],),
                        use_container_width=True,
                    )


# ---------- Keadaan awal ----------
if "percakapan" not in st.session_state:
    st.session_state["percakapan"] = muat_riwayat()
    st.session_state["aktif"] = None

chatbot = muat_chatbot()

# Pertanyaan baru: dari kotak ketik, atau dari contoh di sidebar
pertanyaan = st.chat_input("Tulis pertanyaan") or st.session_state.pop("menunggu", None)

# Kalau ada pertanyaan, siapkan percakapannya DULU supaya halaman langsung tampil sebagai percakapan
if pertanyaan:
    aktif = cari_percakapan(st.session_state["aktif"]) or buat_percakapan(pertanyaan)
    aktif["pesan"].append({"peran": "user", "isi": pertanyaan})
    simpan_riwayat()

aktif = cari_percakapan(st.session_state["aktif"])
if aktif is None:
    st.session_state["aktif"] = None

# ---------- Sidebar ----------
with st.sidebar:
    st.markdown('<p class="merek">Asisten UU PDP</p>', unsafe_allow_html=True)
    with st.container(key="baru"):
        st.button("Percakapan baru", icon=":material/add:", on_click=aksi_baru, use_container_width=True)

    kata = st.text_input(
        "Cari percakapan",
        key="cari",
        placeholder="Cari percakapan, lalu Enter",
        icon=":material/search:",
        label_visibility="collapsed",
    )

    urut = sorted(st.session_state["percakapan"], key=lambda p: p["diubah"], reverse=True)

    if kata.strip():
        # Mode pencarian: satu daftar hasil
        hasil_cari = [p for p in urut if cocok_pencarian(p, kata)]
        st.markdown(f'<p class="label-kecil">Hasil pencarian ({len(hasil_cari)})</p>', unsafe_allow_html=True)
        if not hasil_cari:
            st.markdown('<p class="kosong">Tidak ada percakapan yang cocok.</p>', unsafe_allow_html=True)
        for p in hasil_cari:
            baris_riwayat(p, aktif)
    else:
        disematkan = [p for p in urut if p.get("disematkan", False)]
        lainnya = [p for p in urut if not p.get("disematkan", False)]
        if disematkan:
            st.markdown('<p class="label-kecil">Disematkan</p>', unsafe_allow_html=True)
            for p in disematkan:
                baris_riwayat(p, aktif)
        st.markdown('<p class="label-kecil">Riwayat</p>', unsafe_allow_html=True)
        if not lainnya:
            st.markdown('<p class="kosong">Belum ada percakapan.</p>', unsafe_allow_html=True)
        for p in lainnya:
            baris_riwayat(p, aktif)

    st.write("")
    with st.expander("Petunjuk penggunaan", expanded=True):
        st.markdown(
            "Tanya isi UU Pelindungan Data Pribadi atau data kasus kebocoran data. "
            "Chatbot memilih sendiri sumbernya, dan sumber tertulis di bawah jawaban.\n\n"
            "Jawaban dibuat oleh AI, periksa kembali pasal aslinya. Data kasus bersifat fiktif."
        )
        st.markdown('<p class="label-kecil">Contoh pertanyaan</p>', unsafe_allow_html=True)
        with st.container(key="contoh"):
            for i, contoh in enumerate(CONTOH):
                st.button(contoh, key=f"contoh{i}", on_click=aksi_contoh, args=(contoh,), use_container_width=True)

# ---------- Halaman utama: kosong dan bersih sampai ada percakapan ----------
if aktif is not None:
    kiri, kanan = st.columns([6, 2], vertical_alignment="center")
    with kiri:
        st.markdown(f'<h1 class="judul">{judul_pendek(aktif["judul"], 42)}</h1>', unsafe_allow_html=True)
    with kanan:
        with st.container(key="hapus_atas"):
            with st.popover("Hapus", icon=":material/delete:", use_container_width=True):
                st.write("Hapus percakapan ini? Tindakan ini tidak bisa dibatalkan.")
                with st.container(key="konfirmasi_atas"):
                    st.button("Hapus percakapan", key="hapus_aktif", on_click=aksi_hapus, args=(aktif["id"],))
    st.write("")

    for pesan in aktif["pesan"]:
        with st.chat_message(pesan["peran"]):
            st.markdown(pesan["isi"])
            if pesan.get("meta"):
                tampilkan_sumber(pesan["meta"])

# ---------- Jawab pertanyaan baru ----------
if pertanyaan and aktif is not None:
    with st.chat_message("assistant"):
        try:
            with st.spinner("Mencari jawaban"):
                hasil = chatbot.jawab(pertanyaan)
            st.markdown(hasil["jawaban"])
            tampilkan_sumber(hasil)
            aktif["pesan"].append({"peran": "assistant", "isi": hasil["jawaban"], "meta": hasil})
        except Exception as e:
            pesan_error = f"Jawaban gagal dibuat: {e}. Coba kirim ulang pertanyaan."
            st.error(pesan_error)
            aktif["pesan"].append({"peran": "assistant", "isi": pesan_error})
    aktif["diubah"] = sekarang()
    simpan_riwayat()
    st.rerun()
