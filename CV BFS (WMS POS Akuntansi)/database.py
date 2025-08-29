# wms_web/database.py
import os
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func

db = SQLAlchemy()

# Renamed from MasterSales to MasterKaryawan
class MasterKaryawan(db.Model):
    __tablename__ = 'master_karyawan'
    id = db.Column(db.Integer, primary_key=True)
    nama_karyawan = db.Column(db.String(100), unique=True, nullable=False)
    no_hp = db.Column(db.String(20))
    alamat = db.Column(db.String(255)) # New field
    tgl_masuk_kerja = db.Column(db.String(10)) # DD-MM-YYYY
    jabatan = db.Column(db.String(50)) # New field
    status = db.Column(db.String(20), default='Aktif') # New field (Aktif, Nonaktif)

class MasterBarang(db.Model):
    __tablename__ = 'master_barang'
    id = db.Column(db.Integer, primary_key=True)
    kode_barang = db.Column(db.String(50), unique=True, nullable=False)
    merk = db.Column(db.String(100))
    nama_barang = db.Column(db.String(100))
    stok_awal = db.Column(db.Integer)
    harga_beli = db.Column(db.Integer) # NEW: Harga Beli
    harga_jual_acuan = db.Column(db.Integer) # NEW: Harga Jual Acuan

# NEW: Master Customer
class MasterCustomer(db.Model):
    __tablename__ = 'master_customer'
    id = db.Column(db.Integer, primary_key=True)
    nama_customer = db.Column(db.String(100), unique=True, nullable=False)
    alamat = db.Column(db.String(255))
    no_telp = db.Column(db.String(20))
    email = db.Column(db.String(100)) # ADDED: Email field, nullable=True by default
    npwp = db.Column(db.String(20)) # Optional
    limit_kredit = db.Column(db.Integer) # Optional

# NEW: Master Supplier
class MasterSupplier(db.Model):
    __tablename__ = 'master_supplier'
    id = db.Column(db.Integer, primary_key=True)
    nama_supplier = db.Column(db.String(100), unique=True, nullable=False)
    alamat = db.Column(db.String(255))
    no_telp = db.Column(db.String(20))
    email = db.Column(db.String(100)) # ADDED: Email field, nullable=True by default
    npwp = db.Column(db.String(20)) # Optional
    termin_pembayaran = db.Column(db.String(50)) # Optional (e.g., 'COD', '30 Hari', '60 Hari')


class BarangMasukHeader(db.Model):
    __tablename__ = 'barang_masuk_header'
    id = db.Column(db.Integer, primary_key=True)
    no_inv = db.Column(db.String(50), unique=True, nullable=False)
    tgl_inv = db.Column(db.String(10)) # DD-MM-YYYY
    no_sj = db.Column(db.String(50))
    # MODIFIED: Add id_supplier and jenis_transaksi
    id_supplier = db.Column(db.Integer, db.ForeignKey('master_supplier.id'), nullable=True) # Can be null for non-credit/unknown supplier
    jenis_transaksi = db.Column(db.String(20), nullable=False, default='Tunai') # 'Tunai', 'Kredit'
    tanggal_jatuh_tempo = db.Column(db.String(10)) # DD-MM-YYYY, only for Kredit
    # NEW FIELDS FOR HEADER
    tgl_po = db.Column(db.String(10)) # DD-MM-YYYY
    no_po = db.Column(db.String(50))
    expedisi_total = db.Column(db.Integer) # Total cost for expedition
    bongkar_total = db.Column(db.Integer) # Total cost for unloading


class BarangMasukDetail(db.Model):
    __tablename__ = 'barang_masuk_detail'
    id = db.Column(db.Integer, primary_key=True)
    no_inv = db.Column(db.String(50), nullable=False)
    kode_barang = db.Column(db.String(50), nullable=False)
    merk = db.Column(db.String(100))
    nama_barang = db.Column(db.String(100))
    jumlah = db.Column(db.Integer)
    # NEW FIELDS FOR DETAIL
    harga_perkarton = db.Column(db.Integer)
    polos_perkarton = db.Column(db.Integer)


class BarangKeluarHeader(db.Model):
    __tablename__ = 'barang_keluar_header'
    id = db.Column(db.Integer, primary_key=True)
    no_nota = db.Column(db.String(50), unique=True, nullable=False)
    tgl = db.Column(db.String(10)) # DD-MM-YYYY
    sales = db.Column(db.String(100)) # This 'sales' field might still refer to the old concept, consider if it should be 'karyawan'
    # MODIFIED: Change pembeli to id_customer and add jenis_transaksi
    id_customer = db.Column(db.Integer, db.ForeignKey('master_customer.id'), nullable=True) # Can be null for non-credit/unknown customer
    pembeli_nama = db.Column(db.String(100)) # To store the name if id_customer is null or for quick reference
    jenis_transaksi = db.Column(db.String(20), nullable=False, default='Tunai') # 'Tunai', 'Kredit'
    tanggal_jatuh_tempo = db.Column(db.String(10)) # DD-MM-YYYY, only for Kredit

class BarangKeluarDetail(db.Model):
    __tablename__ = 'barang_keluar_detail'
    id = db.Column(db.Integer, primary_key=True)
    no_nota = db.Column(db.String(50), nullable=False)
    kode_barang = db.Column(db.String(50), nullable=False)
    merk = db.Column(db.String(100))
    nama_barang = db.Column(db.String(100))
    jumlah = db.Column(db.Integer)
    harga_jual = db.Column(db.Integer) # NEW: Harga Jual for each detail item

class StokBarang(db.Model):
    __tablename__ = 'stok_barang'
    id = db.Column(db.Integer, primary_key=True)
    kode_barang = db.Column(db.String(50), unique=True, nullable=False)
    merk = db.Column(db.String(100))
    nama_barang = db.Column(db.String(100))
    awal = db.Column(db.Integer)
    masuk = db.Column(db.Integer)
    keluar = db.Column(db.Integer)
    penyesuaian = db.Column(db.Integer)
    sisa = db.Column(db.Integer)

class OmzetSales(db.Model):
    __tablename__ = 'omzet_sales'
    id = db.Column(db.Integer, primary_key=True)
    nama_sales = db.Column(db.String(100), unique=True, nullable=False) # This still refers to 'sales', consider if it should be 'karyawan'
    omzet_penjualan = db.Column(db.Integer) # This will now store total quantity (dus)
    tmo = db.Column(db.Integer) # This will now store TMO in quantity (dus)
    total_omzet_bersih = db.Column(db.Integer) # This will now store total quantity (dus) after TMO

class PenyesuaianStokLog(db.Model):
    __tablename__ = 'penyesuaian_stok_log'
    id = db.Column(db.Integer, primary_key=True)
    tanggal = db.Column(db.String(10)) # DD-MM-YYYY
    jam = db.Column(db.String(8)) # HH:MM:SS
    kode_barang = db.Column(db.String(50), nullable=False)
    nama_barang = db.Column(db.String(100))
    jumlah_penyesuaian = db.Column(db.Integer)
    keterangan = db.Column(db.String(255))

class Operasional(db.Model):
    __tablename__ = 'operasional'
    id = db.Column(db.Integer, primary_key=True)
    tanggal = db.Column(db.String(10), nullable=False) # DD-MM-YYYY
    kategori = db.Column(db.String(50), nullable=False)
    keterangan = db.Column(db.String(255), nullable=False)
    nominal = db.Column(db.Integer, nullable=False)

class MasterKendaraan(db.Model):
    __tablename__ = 'master_kendaraan'
    id = db.Column(db.Integer, primary_key=True)
    no_polisi = db.Column(db.String(20), unique=True, nullable=False)
    jenis_kendaraan = db.Column(db.String(50))
    tgl_her_1_tahun = db.Column(db.String(10)) # DD-MM-YYYY
    tgl_her_5_tahun = db.Column(db.String(10)) # DD-MM-YYYY
    tgl_kir = db.Column(db.String(10)) # DD-MM-YYYY
    status = db.Column(db.String(20), default='Aktif')

# NEW: User Model for Login
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False) # Storing hashed passwords
    role = db.Column(db.String(50), nullable=False) # 'admin_gudang', 'owner'
    full_name = db.Column(db.String(100), nullable=False) # NEW: Full name for display


def init_db(app):
    with app.app_context():
        db.create_all()

def update_stok_barang_db():
    """Fungsi untuk menghitung ulang dan menyimpan sheet stok_barang di DB"""
    master_barang_data = MasterBarang.query.all()
    barang_masuk_detail_data = BarangMasukDetail.query.all()
    barang_keluar_detail_data = BarangKeluarDetail.query.all()
    penyesuaian_stok_log_data = PenyesuaianStokLog.query.all()

    for item_master in master_barang_data:
        kode = item_master.kode_barang
        merk = item_master.merk
        nama = item_master.nama_barang
        awal = item_master.stok_awal if item_master.stok_awal is not None else 0

        total_masuk = sum(
            [d.jumlah for d in barang_masuk_detail_data if d.kode_barang == kode and d.jumlah is not None]
        )
        total_keluar = sum(
            [d.jumlah for d in barang_keluar_detail_data if d.kode_barang == kode and d.jumlah is not None]
        )
        total_penyesuaian = sum(
            [log.jumlah_penyesuaian for log in penyesuaian_stok_log_data if log.kode_barang == kode and log.jumlah_penyesuaian is not None]
        )

        sisa = awal + total_masuk - total_keluar + total_penyesuaian

        stok_item = StokBarang.query.filter_by(kode_barang=kode).first()
        if stok_item:
            stok_item.merk = merk
            stok_item.nama_barang = nama
            stok_item.awal = awal
            stok_item.masuk = total_masuk
            stok_item.keluar = total_keluar
            stok_item.penyesuaian = total_penyesuaian
            stok_item.sisa = sisa
        else:
            new_stok_item = StokBarang(
                kode_barang=kode,
                merk=merk,
                nama_barang=nama,
                awal=awal,
                masuk=total_masuk,
                keluar=total_keluar,
                penyesuaian=total_penyesuaian,
                sisa=sisa,
            )
            db.session.add(new_stok_item)
    db.session.commit()

def update_omzet_sales_db(start_date_str=None, end_date_str=None):
    """Fungsi untuk menghitung ulang dan menyimpan omzet sales (berdasarkan kuantitas) di DB"""
    sales_data = MasterKaryawan.query.filter_by(jabatan='Sales').all()

    # Fetch all relevant headers and details once to optimize
    all_keluar_headers = BarangKeluarHeader.query.all()
    all_keluar_details = BarangKeluarDetail.query.all()

    # Create a dictionary for quick detail lookup by no_nota
    details_by_nota = {}
    for detail in all_keluar_details:
        if detail.no_nota not in details_by_nota:
            details_by_nota[detail.no_nota] = []
        details_by_nota[detail.no_nota].append(detail)

    # Convert date strings to datetime objects for comparison
    start_date = datetime.strptime(start_date_str, '%d-%m-%Y') if start_date_str else None
    end_date = datetime.strptime(end_date_str, '%d-%m-%Y') if end_date_str else None

    for sales_person in sales_data:
        nama_sales = sales_person.nama_karyawan
        total_quantity_sold = 0

        for header in all_keluar_headers:
            if header.sales == nama_sales:
                try:
                    tgl_trans = datetime.strptime(header.tgl, '%d-%m-%Y')
                except ValueError:
                    continue # Skip invalid dates

                if (start_date and tgl_trans < start_date) or \
                   (end_date and tgl_trans > end_date):
                    continue # Skip dates outside the range

                # Sum quantities from details for this header
                for detail in details_by_nota.get(header.no_nota, []):
                    if detail.jumlah is not None:
                        total_quantity_sold += detail.jumlah

        omzet_item = OmzetSales.query.filter_by(nama_sales=nama_sales).first()
        if omzet_item:
            omzet_item.omzet_penjualan = total_quantity_sold
            # TMO mengurangi kuantitas omzet_penjualan
            omzet_item.total_omzet_bersih = total_quantity_sold - (omzet_item.tmo if omzet_item.tmo is not None else 0)
        else:
            new_omzet_item = OmzetSales(
                nama_sales=nama_sales,
                omzet_penjualan=total_quantity_sold,
                tmo=0, # Default TMO to 0 for new entries
                total_omzet_bersih=total_quantity_sold
            )
            db.session.add(new_omzet_item)
    db.session.commit()

def format_date(dt_obj):
    """Format datetime ke string: DD-MM-YYYY"""
    if isinstance(dt_obj, datetime):
        return dt_obj.strftime("%d-%m-%Y")
    return dt_obj # Return as is if not a datetime object (e.g., already a string)

def parse_date(date_str):
    """Parse string DD-MM-YYYY ke datetime"""
    return datetime.strptime(date_str, "%d-%m-%Y")

def today_str():
    """Tanggal hari ini (string)"""
    return format_date(datetime.today())

def now_str():
    """Jam sekarang (string)"""
    return datetime.now().strftime("%H:%M:%S")

def generate_kode(merk, nama_barang):
    # Kode merk: ambil huruf depan tiap kata (maks 3 huruf)
    merk_words = merk.strip().split()
    inisial_merk = "".join([w[0].upper() for w in merk_words[:3]])

    # Kode barang: ambil huruf pertama dari nama barang
    nama_words = nama_barang.strip().split()
    if len(nama_words) >= 2:
        inisial_barang = nama_words[0][0].upper()
        sisa_nama = " ".join(nama_words[1:])
    elif len(nama_words) == 1:
        inisial_barang = nama_words[0][0].upper()
        sisa_nama = ""
    else:
        inisial_barang = ""
        sisa_nama = ""

    # Format akhir
    kode = f"{inisial_merk}-{inisial_barang}"
    if sisa_nama:
        kode += f" {sisa_nama}"

    return kode.strip()
