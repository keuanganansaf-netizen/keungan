# wms_web/app.py
import os
from datetime import datetime, timedelta
import json
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from flask import Flask, render_template, request, redirect, url_for, jsonify, send_file, session, flash
from sqlalchemy import func
from database import db, init_db, update_stok_barang_db, update_omzet_sales_db, \
                     MasterKaryawan, MasterBarang, BarangMasukHeader, BarangMasukDetail, \
                     BarangKeluarHeader, BarangKeluarDetail, StokBarang, OmzetSales, \
                     PenyesuaianStokLog, Operasional, MasterKendaraan, User, \
                     MasterCustomer, MasterSupplier, \
                     format_date, parse_date, today_str, now_str, generate_kode
from dotenv import load_dotenv
import io
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

load_dotenv()

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///wms.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'supersecretkey')

db.init_app(app)

initialized = False

@app.before_request
def create_tables():
    global initialized
    if not initialized:
        init_db(app)
        with app.app_context():
            if not StokBarang.query.first():
                update_stok_barang_db()
            if not OmzetSales.query.first():
                update_omzet_sales_db()
        initialized = True

def is_logged_in():
    return 'logged_in' in session and session['logged_in']

def get_user_role():
    return session.get('role')

def get_full_user_name():
    return session.get('full_name')

def role_required(allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not is_logged_in():
                flash('Anda harus login untuk mengakses halaman ini.', 'danger')
                return redirect(url_for('login'))
            if get_user_role() not in allowed_roles:
                flash('Anda tidak memiliki izin untuk mengakses halaman ini.', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

@app.before_request
def check_login_status():
    if request.endpoint not in ['login', 'create_first_user', 'static'] and not is_logged_in():
        flash('Anda harus login untuk mengakses halaman ini.', 'danger')
        return redirect(url_for('login'))

@app.route('/')
def index():
    if not is_logged_in():
        return redirect(url_for('login'))
    return redirect(url_for('dashboard'))

@app.route('/dashboard')
@role_required(['admin_gudang', 'owner'])
def dashboard():
    return render_template('dashboard.html')

@app.route('/master_karyawan')
@role_required(['owner', 'admin_gudang'])
def master_karyawan():
    return render_template('master_karyawan.html')

@app.route('/master_barang')
@role_required(['owner', 'admin_gudang'])
def master_barang():
    return render_template('master_barang.html')

# NEW: Route for Master Customer
@app.route('/master_customer')
@role_required(['owner', 'admin_gudang'])
def master_customer():
    return render_template('master_customer.html')

# NEW: Route for Master Supplier
@app.route('/master_supplier')
@role_required(['owner', 'admin_gudang'])
def master_supplier():
    return render_template('master_supplier.html')

@app.route('/barang_masuk')
@role_required(['admin_gudang', 'owner'])
def barang_masuk():
    return render_template('barang_masuk.html')

@app.route('/barang_keluar')
@role_required(['admin_gudang', 'owner'])
def barang_keluar():
    return render_template('barang_keluar.html')

@app.route('/stok_barang')
@role_required(['admin_gudang', 'owner'])
def stok_barang():
    return render_template('stok_barang.html')

@app.route('/omzet_sales')
@role_required(['owner'])
def omzet_sales():
    return render_template('omzet_sales.html')

@app.route('/histori')
@role_required(['admin_gudang', 'owner'])
def histori():
    return render_template('histori.html')

@app.route('/penyesuaian_stok')
@role_required(['admin_gudang', 'owner'])
def penyesuaian_stok():
    return render_template('penyesuaian_stok.html')

@app.route('/operasional')
@role_required(['admin_gudang', 'owner'])
def operasional():
    return render_template('operasional.html')

@app.route('/master_kendaraan')
@role_required(['owner', 'admin_gudang'])
def master_kendaraan():
    return render_template('master_kendaraan.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if is_logged_in():
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            session['logged_in'] = True
            session['username'] = user.username
            session['role'] = user.role
            # NEW: Store full_name in session
            session['full_name'] = user.full_name
            flash('Berhasil login!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Username atau password salah.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Anda telah logout.', 'success')
    return redirect(url_for('login'))

@app.route('/create_first_user')
def create_first_user():
    with app.app_context():
        if not User.query.first():
            hashed_password_owner = generate_password_hash('owner123', method='pbkdf2:sha256')
            owner_user = User(username='owner', password=hashed_password_owner, role='owner', full_name='Pemilik Usaha')
            db.session.add(owner_user)

            hashed_password_admin = generate_password_hash('admin123', method='pbkdf2:sha256')
            admin_user = User(username='admin_gudang', password=hashed_password_admin, role='admin_gudang', full_name='Galuh')
            db.session.add(admin_user)

            db.session.commit()
            return "User  'owner' (pass: owner123, full_name: Pemilik Usaha) dan 'admin_gudang' (pass: admin123, full_name: Galuh) berhasil dibuat. Silakan hapus rute ini setelah setup."
        return "User  sudah ada."

@app.route('/api/dashboard_summary')
@role_required(['admin_gudang', 'owner'])
def api_dashboard_summary():
    today = today_str()

    total_masuk = 0
    masuk_headers_today = BarangMasukHeader.query.filter_by(tgl_inv=today).all()
    for h in masuk_headers_today:
        details = BarangMasukDetail.query.filter_by(no_inv=h.no_inv).all()
        total_masuk += sum([d.jumlah for d in details if d.jumlah is not None])

    total_keluar = 0
    keluar_headers_today = BarangKeluarHeader.query.filter_by(tgl=today).all()
    for h in keluar_headers_today:
        details = BarangKeluarDetail.query.filter_by(no_nota=h.no_nota).all()
        total_keluar += sum([d.jumlah for d in details if d.jumlah is not None])

    total_plus = 0
    total_minus = 0
    penyesuaian_today = PenyesuaianStokLog.query.filter_by(tanggal=today).all()
    for log in penyesuaian_today:
        if log.jumlah_penyesuaian is not None:
            if log.jumlah_penyesuaian > 0:
                total_plus += log.jumlah_penyesuaian
            else:
                total_minus += abs(log.jumlah_penyesuaian)

    total_operasional = 0
    operasional_today = Operasional.query.filter_by(tanggal=today).all()
    total_operasional = sum([op.nominal for op in operasional_today if op.nominal is not None])

    total_stok = db.session.query(db.func.sum(StokBarang.sisa)).scalar() or 0

    barang_hampir_habis = StokBarang.query.filter(StokBarang.sisa < 5).all()
    hampir_habis_data = [
        {'kode': b.kode_barang, 'nama': b.nama_barang, 'sisa': b.sisa}
        for b in barang_hampir_habis
    ]

    return jsonify({
        'total_masuk': total_masuk,
        'total_keluar': total_keluar,
        'total_plus_penyesuaian': total_plus,
        'total_minus_penyesuaian': total_minus,
        'total_stok': total_stok,
        'total_operasional': total_operasional,
        'barang_hampir_habis': hampir_habis_data
    })

# ... (lanjut ke bagian berikutnya)
@app.route('/api/master_karyawan', methods=['GET', 'POST'])
@role_required(['owner', 'admin_gudang'])
def api_master_karyawan():
    if request.method == 'POST':
        if get_user_role() not in ['owner', 'admin_gudang']:
            return jsonify({'success': False, 'message': 'Anda tidak memiliki izin untuk menambah karyawan.'}), 403

        data = request.get_json()
        nama = data.get('nama_karyawan')
        hp = data.get('no_hp')
        alamat = data.get('alamat')
        tgl = data.get('tgl_masuk_kerja')
        jabatan = data.get('jabatan')
        status = data.get('status')

        if not nama or not hp or not alamat or not tgl or not jabatan or not status:
            return jsonify({'success': False, 'message': 'Semua field wajib diisi.'}), 400

        existing_karyawan = MasterKaryawan.query.filter_by(nama_karyawan=nama).first()
        if existing_karyawan:
            return jsonify({'success': False, 'message': f"Karyawan '{nama}' sudah ada."}), 409

        new_karyawan = MasterKaryawan(
            nama_karyawan=nama,
            no_hp=hp,
            alamat=alamat,
            tgl_masuk_kerja=tgl,
            jabatan=jabatan,
            status=status
        )
        db.session.add(new_karyawan)
        db.session.commit()
        return jsonify({'success': True, 'message': f"Karyawan '{nama}' berhasil ditambahkan."})
    else:
        karyawan_data = MasterKaryawan.query.all()
        return jsonify([
            {
                'id': k.id,
                'nama_karyawan': k.nama_karyawan,
                'no_hp': k.no_hp,
                'alamat': k.alamat,
                'tgl_masuk_kerja': k.tgl_masuk_kerja,
                'jabatan': k.jabatan,
                'status': k.status
            }
            for k in karyawan_data
        ])

@app.route('/api/master_karyawan/<int:id>', methods=['PUT'])
@role_required(['owner'])
def api_update_karyawan(id):
    data = request.get_json()
    karyawan = MasterKaryawan.query.get(id)
    if not karyawan:
        return jsonify({'success': False, 'message': 'Karyawan tidak ditemukan.'}), 404

    karyawan.nama_karyawan = data.get('nama_karyawan', karyawan.nama_karyawan)
    karyawan.no_hp = data.get('no_hp', karyawan.no_hp)
    karyawan.alamat = data.get('alamat', karyawan.alamat)
    karyawan.tgl_masuk_kerja = data.get('tgl_masuk_kerja', karyawan.tgl_masuk_kerja)
    karyawan.jabatan = data.get('jabatan', karyawan.jabatan)
    karyawan.status = data.get('status', karyawan.status)

    db.session.commit()
    return jsonify({'success': True, 'message': f"Data karyawan '{karyawan.nama_karyawan}' berhasil diperbarui."})

@app.route('/api/master_karyawan/<int:id>', methods=['DELETE'])
@role_required(['owner'])
def api_delete_karyawan(id):
    karyawan = MasterKaryawan.query.get(id)
    if not karyawan:
        return jsonify({'success': False, 'message': 'Karyawan tidak ditemukan.'}), 404

    db.session.delete(karyawan)
    db.session.commit()
    return jsonify({'success': True, 'message': f"Karyawan '{karyawan.nama_karyawan}' berhasil dihapus."})

@app.route('/api/master_barang', methods=['GET', 'POST'])
@role_required(['owner', 'admin_gudang'])
def api_master_barang():
    if request.method == 'POST':
        if get_user_role() not in ['owner', 'admin_gudang']:
            return jsonify({'success': False, 'message': 'Anda tidak memiliki izin untuk menambah barang.'}), 403

        data = request.get_json()
        merk = data.get('merk')
        nama = data.get('nama_barang')
        stok_awal = data.get('stok_awal')
        harga_beli = data.get('harga_beli')
        harga_jual_acuan = data.get('harga_jual_acuan')

        if not merk or not nama or stok_awal is None:
            return jsonify({'success': False, 'message': 'Merk, Nama Barang, dan Stok Awal wajib diisi.'}), 400

        try:
            stok_awal = int(stok_awal)
        except ValueError:
            return jsonify({'success': False, 'message': 'Stok Awal harus berupa angka.'}), 400

        if get_user_role() == 'owner' and harga_beli is not None:
            try:
                harga_beli = int(harga_beli)
            except ValueError:
                return jsonify({'success': False, 'message': 'Harga Beli harus berupa angka.'}), 400
        else:
            harga_beli = None

        if harga_jual_acuan is not None:
            try:
                harga_jual_acuan = int(harga_jual_acuan)
            except ValueError:
                return jsonify({'success': False, 'message': 'Harga Jual Acuan harus berupa angka.'}), 400

        kode = generate_kode(merk, nama)

        existing_barang_by_kode = MasterBarang.query.filter_by(kode_barang=kode).first()
        if existing_barang_by_kode:
            return jsonify({'success': False, 'message': f"Kode barang '{kode}' sudah ada. Silakan gunakan merk atau nama barang yang berbeda."}), 409

        new_barang = MasterBarang(
            kode_barang=kode,
            merk=merk,
            nama_barang=nama,
            stok_awal=stok_awal,
            harga_beli=harga_beli,
            harga_jual_acuan=harga_jual_acuan
        )
        db.session.add(new_barang)
        db.session.commit()
        with app.app_context():
            update_stok_barang_db()
        return jsonify({'success': True, 'message': f"Barang '{nama}' berhasil ditambahkan."})

    else:
        if not is_logged_in():
            return jsonify({'success': False, 'message': 'Anda harus login untuk melihat data barang.'}), 401

        barang_data = MasterBarang.query.all()
        user_role = get_user_role()

        result = []
        for b in barang_data:
            item = {
                'id': b.id,
                'kode_barang': b.kode_barang,
                'merk': b.merk,
                'nama_barang': b.nama_barang,
                'stok_awal': b.stok_awal,
                'harga_jual_acuan': b.harga_jual_acuan
            }
            if user_role == 'owner':
                item['harga_beli'] = b.harga_beli
            result.append(item)
        return jsonify(result)

@app.route('/api/master_barang/<int:id>', methods=['PUT'])
@role_required(['owner'])
def api_update_barang(id):
    data = request.get_json()
    barang = MasterBarang.query.get(id)
    if not barang:
        return jsonify({'success': False, 'message': 'Barang tidak ditemukan.'}), 404

    barang.merk = data.get('merk', barang.merk)
    barang.nama_barang = data.get('nama_barang', barang.nama_barang)
    barang.stok_awal = data.get('stok_awal', barang.stok_awal)

    if get_user_role() == 'owner':
        if 'harga_beli' in data:
            try:
                barang.harga_beli = int(data['harga_beli']) if data['harga_beli'] is not None else None
            except ValueError:
                return jsonify({'success': False, 'message': 'Harga Beli harus berupa angka.'}), 400
        if 'harga_jual_acuan' in data:
            try:
                barang.harga_jual_acuan = int(data['harga_jual_acuan']) if data['harga_jual_acuan'] is not None else None
            except ValueError:
                return jsonify({'success': False, 'message': 'Harga Jual Acuan harus berupa angka.'}), 400

    db.session.commit()
    with app.app_context():
        update_stok_barang_db()
    return jsonify({'success': True, 'message': f"Data barang '{barang.nama_barang}' berhasil diperbarui."})

@app.route('/api/master_barang/<int:id>', methods=['DELETE'])
@role_required(['owner'])
def api_delete_barang(id):
    barang = MasterBarang.query.get(id)
    if not barang:
        return jsonify({'success': False, 'message': 'Barang tidak ditemukan.'}), 404

    db.session.delete(barang)
    db.session.commit()
    with app.app_context():
        update_stok_barang_db()
    return jsonify({'success': True, 'message': f"Barang '{barang.nama_barang}' berhasil dihapus."})

@app.route('/api/generate_kode_barang', methods=['POST'])
@role_required(['owner', 'admin_gudang'])
def api_generate_kode_barang():
    data = request.get_json()
    merk = data.get('merk', '')
    nama_barang = data.get('nama_barang', '')
    kode = generate_kode(merk, nama_barang)
    return jsonify({'kode_barang': kode})

# NEW: API for Master Customer
@app.route('/api/master_customer', methods=['GET', 'POST'])
@role_required(['owner', 'admin_gudang'])
def api_master_customer():
    if request.method == 'POST':
        if get_user_role() not in ['owner', 'admin_gudang']:
            return jsonify({'success': False, 'message': 'Anda tidak memiliki izin untuk menambah customer.'}), 403

        data = request.get_json()
        nama = data.get('nama_customer')
        alamat = data.get('alamat')
        no_telp = data.get('no_telp')
        email = data.get('email') # ADDED
        npwp = data.get('npwp')
        limit_kredit = data.get('limit_kredit')

        if not nama:
            return jsonify({'success': False, 'message': 'Nama Customer wajib diisi.'}), 400

        existing_customer = MasterCustomer.query.filter_by(nama_customer=nama).first()
        if existing_customer:
            return jsonify({'success': False, 'message': f"Customer '{nama}' sudah ada."}), 409

        try:
            limit_kredit = int(limit_kredit) if limit_kredit else None
        except ValueError:
            return jsonify({'success': False, 'message': 'Limit Kredit harus berupa angka.'}), 400

        new_customer = MasterCustomer(
            nama_customer=nama,
            alamat=alamat,
            no_telp=no_telp,
            email=email, # ADDED
            npwp=npwp,
            limit_kredit=limit_kredit
        )
        db.session.add(new_customer)
        db.session.commit()
        return jsonify({'success': True, 'message': f"Customer '{nama}' berhasil ditambahkan."})
    else:
        customer_data = MasterCustomer.query.all()
        return jsonify([
            {
                'id': c.id,
                'nama_customer': c.nama_customer,
                'alamat': c.alamat,
                'no_telp': c.no_telp,
                'email': c.email, # ADDED
                'npwp': c.npwp,
                'limit_kredit': c.limit_kredit
            }
            for c in customer_data
        ])

@app.route('/api/master_customer/<int:id>', methods=['PUT'])
@role_required(['owner'])
def api_update_customer(id):
    data = request.get_json()
    customer = MasterCustomer.query.get(id)
    if not customer:
        return jsonify({'success': False, 'message': 'Customer tidak ditemukan.'}), 404

    customer.nama_customer = data.get('nama_customer', customer.nama_customer)
    customer.alamat = data.get('alamat', customer.alamat)
    customer.no_telp = data.get('no_telp', customer.no_telp)
    customer.email = data.get('email', customer.email) # ADDED
    customer.npwp = data.get('npwp', customer.npwp)

    if 'limit_kredit' in data:
        try:
            customer.limit_kredit = int(data['limit_kredit']) if data['limit_kredit'] else None
        except ValueError:
            return jsonify({'success': False, 'message': 'Limit Kredit harus berupa angka.'}), 400

    db.session.commit()
    return jsonify({'success': True, 'message': f"Data customer '{customer.nama_customer}' berhasil diperbarui."})

@app.route('/api/master_customer/<int:id>', methods=['DELETE'])
@role_required(['owner'])
def api_delete_customer(id):
    customer = MasterCustomer.query.get(id)
    if not customer:
        return jsonify({'success': False, 'message': 'Customer tidak ditemukan.'}), 404

    db.session.delete(customer)
    db.session.commit()
    return jsonify({'success': True, 'message': f"Customer '{customer.nama_customer}' berhasil dihapus."})

# NEW: API for Master Supplier
@app.route('/api/master_supplier', methods=['GET', 'POST'])
@role_required(['owner', 'admin_gudang'])
def api_master_supplier():
    if request.method == 'POST':
        if get_user_role() not in ['owner', 'admin_gudang']:
            return jsonify({'success': False, 'message': 'Anda tidak memiliki izin untuk menambah supplier.'}), 403

        data = request.get_json()
        nama = data.get('nama_supplier')
        alamat = data.get('alamat')
        no_telp = data.get('no_telp')
        email = data.get('email') # ADDED
        npwp = data.get('npwp')
        termin_pembayaran = data.get('termin_pembayaran')

        if not nama:
            return jsonify({'success': False, 'message': 'Nama Supplier wajib diisi.'}), 400

        existing_supplier = MasterSupplier.query.filter_by(nama_supplier=nama).first()
        if existing_supplier:
            return jsonify({'success': False, 'message': f"Supplier '{nama}' sudah ada."}), 409

        new_supplier = MasterSupplier(
            nama_supplier=nama,
            alamat=alamat,
            no_telp=no_telp,
            email=email, # ADDED
            npwp=npwp,
            termin_pembayaran=termin_pembayaran
        )
        db.session.add(new_supplier)
        db.session.commit()
        return jsonify({'success': True, 'message': f"Supplier '{nama}' berhasil ditambahkan."})
    else:
        supplier_data = MasterSupplier.query.all()
        return jsonify([
            {
                'id': s.id,
                'nama_supplier': s.nama_supplier,
                'alamat': s.alamat,
                'no_telp': s.no_telp,
                'email': s.email, # ADDED
                'npwp': s.npwp,
                'termin_pembayaran': s.termin_pembayaran
            }
            for s in supplier_data
        ])

@app.route('/api/master_supplier/<int:id>', methods=['PUT'])
@role_required(['owner'])
def api_update_supplier(id):
    data = request.get_json()
    supplier = MasterSupplier.query.get(id)
    if not supplier:
        return jsonify({'success': False, 'message': 'Supplier tidak ditemukan.'}), 404

    supplier.nama_supplier = data.get('nama_supplier', supplier.nama_supplier)
    supplier.alamat = data.get('alamat', supplier.alamat)
    supplier.no_telp = data.get('no_telp', supplier.no_telp)
    supplier.email = data.get('email', supplier.email) # ADDED
    supplier.npwp = data.get('npwp', supplier.npwp)
    supplier.termin_pembayaran = data.get('termin_pembayaran', supplier.termin_pembayaran)

    db.session.commit()
    return jsonify({'success': True, 'message': f"Data supplier '{supplier.nama_supplier}' berhasil diperbarui."})

@app.route('/api/master_supplier/<int:id>', methods=['DELETE'])
@role_required(['owner'])
def api_delete_supplier(id):
    supplier = MasterSupplier.query.get(id)
    if not supplier:
        return jsonify({'success': False, 'message': 'Supplier tidak ditemukan.'}), 404

    db.session.delete(supplier)
    db.session.commit()
    return jsonify({'success': True, 'message': f"Supplier '{supplier.nama_supplier}' berhasil dihapus."})

# ... (lanjut ke bagian berikutnya)
@app.route('/api/barang_masuk_data', methods=['GET'])
@role_required(['admin_gudang', 'owner'])
def api_barang_masuk_data():
    master_barang_data = MasterBarang.query.all()
    master_supplier_data = MasterSupplier.query.all() # NEW: Fetch suppliers
    return jsonify({
        'barang': [{'kode_barang': b.kode_barang, 'merk': b.merk, 'nama_barang': b.nama_barang} for b in master_barang_data],
        'supplier': [{'id': s.id, 'nama_supplier': s.nama_supplier} for s in master_supplier_data] # NEW: Return supplier data
    })

@app.route('/api/barang_masuk', methods=['POST'])
@role_required(['admin_gudang', 'owner'])
def api_barang_masuk():
    data = request.get_json()
    tgl_inv = data.get('tgl_inv')
    no_inv = data.get('no_inv')
    no_sj = data.get('no_sj')
    tgl_po = data.get('tgl_po') # NEW
    no_po = data.get('no_po') # NEW
    id_supplier = data.get('id_supplier')
    jenis_transaksi = data.get('jenis_transaksi')
    tanggal_jatuh_tempo = data.get('tanggal_jatuh_tempo')
    expedisi_total = data.get('expedisi_total') # NEW
    bongkar_total = data.get('bongkar_total') # NEW
    items = data.get('items')

    if not tgl_inv or not no_inv or not items or not jenis_transaksi:
        return jsonify({'success': False, 'message': 'Data header (Tanggal INV, No INV, Jenis Transaksi) dan item wajib diisi.'}), 400

    if jenis_transaksi == 'Kredit' and not id_supplier:
        return jsonify({'success': False, 'message': 'Untuk transaksi Kredit, Supplier wajib dipilih.'}), 400

    if jenis_transaksi == 'Kredit' and not tanggal_jatuh_tempo:
        return jsonify({'success': False, 'message': 'Untuk transaksi Kredit, Tanggal Jatuh Tempo wajib diisi.'}), 400

    existing_header = BarangMasukHeader.query.filter_by(no_inv=no_inv).first()
    if existing_header:
        return jsonify({'success': False, 'message': f"Nomor INV '{no_inv}' sudah ada."}), 409

    try:
        expedisi_total = int(expedisi_total) if expedisi_total else None
        bongkar_total = int(bongkar_total) if bongkar_total else None
    except ValueError:
        return jsonify({'success': False, 'message': 'Expedisi Total dan Bongkar Total harus berupa angka.'}), 400

    new_header = BarangMasukHeader(
        tgl_inv=tgl_inv,
        no_inv=no_inv,
        no_sj=no_sj,
        tgl_po=tgl_po, # NEW
        no_po=no_po, # NEW
        id_supplier=id_supplier,
        jenis_transaksi=jenis_transaksi,
        tanggal_jatuh_tempo=tanggal_jatuh_tempo if jenis_transaksi == 'Kredit' else None,
        expedisi_total=expedisi_total, # NEW
        bongkar_total=bongkar_total # NEW
    )
    db.session.add(new_header)

    for item in items:
        try:
            harga_perkarton = int(item['harga_perkarton']) if item['harga_perkarton'] else None
            polos_perkarton = int(item['polos_perkarton']) if item['polos_perkarton'] else None
        except ValueError:
            return jsonify({'success': False, 'message': f"Harga per Karton atau Polos per Karton untuk {item['nama']} harus berupa angka."}), 400

        new_detail = BarangMasukDetail(
            no_inv=no_inv,
            kode_barang=item['kode'],
            merk=item['merk'],
            nama_barang=item['nama'],
            jumlah=item['jumlah'],
            harga_perkarton=harga_perkarton, # NEW
            polos_perkarton=polos_perkarton # NEW
        )
        db.session.add(new_detail)
    db.session.commit()
    with app.app_context():
        update_stok_barang_db()
    return jsonify({'success': True, 'message': f"Transaksi pembelian '{no_inv}' berhasil disimpan."})

# NEW: API to get single Barang Masuk transaction for editing
@app.route('/api/barang_masuk/<int:header_id>', methods=['GET'])
@role_required(['owner'])
def api_get_barang_masuk(header_id):
    header = BarangMasukHeader.query.get(header_id)
    if not header:
        return jsonify({'success': False, 'message': 'Transaksi barang masuk tidak ditemukan.'}), 404

    details = BarangMasukDetail.query.filter_by(no_inv=header.no_inv).all()

    supplier_name = None
    if header.id_supplier:
        supplier = MasterSupplier.query.get(header.id_supplier)
        if supplier:
            supplier_name = supplier.nama_supplier

    return jsonify({
        'id': header.id,
        'tgl_inv': header.tgl_inv,
        'no_inv': header.no_inv,
        'no_sj': header.no_sj,
        'tgl_po': header.tgl_po,
        'no_po': header.no_po,
        'id_supplier': header.id_supplier,
        'nama_supplier': supplier_name,
        'jenis_transaksi': header.jenis_transaksi,
        'tanggal_jatuh_tempo': header.tanggal_jatuh_tempo,
        'expedisi_total': header.expedisi_total,
        'bongkar_total': header.bongkar_total,
        'items': [{
            'id': d.id,
            'kode_barang': d.kode_barang,
            'merk': d.merk,
            'nama_barang': d.nama_barang,
            'jumlah': d.jumlah,
            'harga_perkarton': d.harga_perkarton,
            'polos_perkarton': d.polos_perkarton
        } for d in details]
    })

# NEW: API to update Barang Masuk transaction
@app.route('/api/barang_masuk/<int:header_id>', methods=['PUT'])
@role_required(['owner'])
def api_update_barang_masuk(header_id):
    data = request.get_json()
    header = BarangMasukHeader.query.get(header_id)
    if not header:
        return jsonify({'success': False, 'message': 'Transaksi barang masuk tidak ditemukan.'}), 404

    tgl_inv = data.get('tgl_inv')
    no_inv = data.get('no_inv')
    no_sj = data.get('no_sj')
    tgl_po = data.get('tgl_po')
    no_po = data.get('no_po')
    id_supplier = data.get('id_supplier')
    jenis_transaksi = data.get('jenis_transaksi')
    tanggal_jatuh_tempo = data.get('tanggal_jatuh_tempo')
    expedisi_total = data.get('expedisi_total')
    bongkar_total = data.get('bongkar_total')
    items = data.get('items')

    if not tgl_inv or not no_inv or not items or not jenis_transaksi:
        return jsonify({'success': False, 'message': 'Data header (Tanggal INV, No INV, Jenis Transaksi) dan item wajib diisi.'}), 400

    if jenis_transaksi == 'Kredit' and not id_supplier:
        return jsonify({'success': False, 'message': 'Untuk transaksi Kredit, Supplier wajib dipilih.'}), 400

    if jenis_transaksi == 'Kredit' and not tanggal_jatuh_tempo:
        return jsonify({'success': False, 'message': 'Untuk transaksi Kredit, Tanggal Jatuh Tempo wajib diisi.'}), 400

    # Check if new no_inv already exists for another transaction
    existing_header_with_new_no_inv = BarangMasukHeader.query.filter(
        BarangMasukHeader.no_inv == no_inv,
        BarangMasukHeader.id != header_id
    ).first()
    if existing_header_with_new_no_inv:
        return jsonify({'success': False, 'message': f"Nomor INV '{no_inv}' sudah digunakan oleh transaksi lain."}), 409

    try:
        expedisi_total = int(expedisi_total) if expedisi_total else None
        bongkar_total = int(bongkar_total) if bongkar_total else None
    except ValueError:
        return jsonify({'success': False, 'message': 'Expedisi Total dan Bongkar Total harus berupa angka.'}), 400

    # Update header
    header.tgl_inv = tgl_inv
    header.no_inv = no_inv
    header.no_sj = no_sj
    header.tgl_po = tgl_po
    header.no_po = no_po
    header.id_supplier = id_supplier
    header.jenis_transaksi = jenis_transaksi
    header.tanggal_jatuh_tempo = tanggal_jatuh_tempo if jenis_transaksi == 'Kredit' else None
    header.expedisi_total = expedisi_total
    header.bongkar_total = bongkar_total

    # Update details
    # Delete existing details for this header
    BarangMasukDetail.query.filter_by(no_inv=header.no_inv).delete()

    # Add new details
    for item in items:
        try:
            harga_perkarton = int(item['harga_perkarton']) if item['harga_perkarton'] else None
            polos_perkarton = int(item['polos_perkarton']) if item['polos_perkarton'] else None
        except ValueError:
            db.session.rollback() # Rollback if any item data is invalid
            return jsonify({'success': False, 'message': f"Harga per Karton atau Polos per Karton untuk {item['nama_barang']} harus berupa angka."}), 400

        new_detail = BarangMasukDetail(
            no_inv=no_inv,
            kode_barang=item['kode_barang'],
            merk=item['merk'],
            nama_barang=item['nama_barang'],
            jumlah=item['jumlah'],
            harga_perkarton=harga_perkarton,
            polos_perkarton=polos_perkarton
        )
        db.session.add(new_detail)

    db.session.commit()
    with app.app_context():
        update_stok_barang_db() # Recalculate stock after update
    return jsonify({'success': True, 'message': f"Transaksi pembelian '{no_inv}' berhasil diperbarui."})

# NEW: API to delete Barang Masuk transaction
@app.route('/api/barang_masuk/<int:header_id>', methods=['DELETE'])
@role_required(['owner'])
def api_delete_barang_masuk(header_id):
    header = BarangMasukHeader.query.get(header_id)
    if not header:
        return jsonify({'success': False, 'message': 'Transaksi barang masuk tidak ditemukan.'}), 404

    try:
        # Delete associated details first
        BarangMasukDetail.query.filter_by(no_inv=header.no_inv).delete()
        # Then delete the header
        db.session.delete(header)
        db.session.commit()
        with app.app_context():
            update_stok_barang_db() # Recalculate stock after deletion
        return jsonify({'success': True, 'message': f"Transaksi pembelian '{header.no_inv}' berhasil dihapus."})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Gagal menghapus transaksi: {str(e)}'}), 500

# ... (kode API lainnya tetap sama, tidak perlu diubah untuk perhitungan HPP)

# Jika Anda ingin saya lanjutkan mengirim file lain atau bagian lain, silakan beri tahu.
@app.route('/api/barang_keluar_data', methods=['GET'])
@role_required(['admin_gudang', 'owner'])
def api_barang_keluar_data():
    master_barang_data = MasterBarang.query.all()
    master_sales_data = MasterKaryawan.query.filter_by(jabatan='Sales').all()
    master_customer_data = MasterCustomer.query.all() # NEW: Fetch customers
    return jsonify({
        'barang': [{'kode_barang': b.kode_barang, 'merk': b.merk, 'nama_barang': b.nama_barang, 'harga_jual_acuan': b.harga_jual_acuan} for b in master_barang_data],
        'sales': [{'nama_sales': s.nama_karyawan} for s in master_sales_data],
        'customer': [{'id': c.id, 'nama_customer': c.nama_customer} for c in master_customer_data] # NEW: Return customer data
    })

@app.route('/api/barang_keluar', methods=['POST'])
@role_required(['admin_gudang', 'owner'])
def api_barang_keluar():
    data = request.get_json()
    no_nota = data.get('no_nota')
    tgl = data.get('tgl')
    sales = data.get('sales')
    id_customer = data.get('id_customer') # NEW
    pembeli_nama = data.get('pembeli_nama') # NEW
    jenis_transaksi = data.get('jenis_transaksi') # NEW
    tanggal_jatuh_tempo = data.get('tanggal_jatuh_tempo') # NEW
    items = data.get('items')

    if not no_nota or not tgl or not sales or not jenis_transaksi or not items:
        return jsonify({'success': False, 'message': 'Data header (No Nota, Tanggal, Sales, Jenis Transaksi) dan item wajib diisi.'}), 400

    # Validation based on jenis_transaksi
    if jenis_transaksi == 'Kredit':
        if not id_customer:
            return jsonify({'success': False, 'message': 'Untuk transaksi Kredit, Customer wajib dipilih.'}), 400
        if not tanggal_jatuh_tempo:
            return jsonify({'success': False, 'message': 'Untuk transaksi Kredit, Tanggal Jatuh Tempo wajib diisi.'}), 400
    elif jenis_transaksi == 'Tunai':
        if not pembeli_nama:
            return jsonify({'success': False, 'message': 'Untuk transaksi Tunai, Nama Pembeli wajib diisi.'}), 400
        id_customer = None
        tanggal_jatuh_tempo = None

    existing_header = BarangKeluarHeader.query.filter_by(no_nota=no_nota).first()
    if existing_header:
        return jsonify({'success': False, 'message': f"Nomor Nota '{no_nota}' sudah ada."}), 409

    for item in items:
        stok_item = StokBarang.query.filter_by(kode_barang=item['kode']).first()
        if not stok_item or stok_item.sisa < item['jumlah']:
            return jsonify({'success': False, 'message': f"Stok barang '{item['nama']}' tidak cukup. Sisa: {stok_item.sisa if stok_item else 0}, Diminta: {item['jumlah']}"}), 400

    new_header = BarangKeluarHeader(
        no_nota=no_nota,
        tgl=tgl,
        sales=sales,
        id_customer=id_customer,
        pembeli_nama=pembeli_nama,
        jenis_transaksi=jenis_transaksi,
        tanggal_jatuh_tempo=tanggal_jatuh_tempo
    )
    db.session.add(new_header)

    for item in items:
        new_detail = BarangKeluarDetail(
            no_nota=no_nota,
            kode_barang=item['kode'],
            merk=item['merk'],
            nama_barang=item['nama'],
            jumlah=item['jumlah'],
            harga_jual=item['harga_jual']
        )
        db.session.add(new_detail)
    db.session.commit()
    with app.app_context():
        update_stok_barang_db()
    return jsonify({'success': True, 'message': f"Transaksi penjualan '{no_nota}' berhasil disimpan."})

@app.route('/api/stok_barang', methods=['GET'])
@role_required(['admin_gudang', 'owner'])
def api_stok_barang():
    with app.app_context():
        update_stok_barang_db()
    stok_data = StokBarang.query.all()
    return jsonify([
        {'id': s.id, 'kode_barang': s.kode_barang, 'merk': s.merk, 'nama_barang': s.nama_barang,
         'awal': s.awal, 'masuk': s.masuk, 'keluar': s.keluar, 'penyesuaian': s.penyesuaian, 'sisa': s.sisa}
        for s in stok_data
    ])

@app.route('/api/omzet_sales', methods=['GET'])
@role_required(['owner'])
def api_omzet_sales():
    start_date = request.args.get('dari_tanggal')
    end_date = request.args.get('sampai_tanggal')

    with app.app_context():
        update_omzet_sales_db(start_date, end_date)
    omzet_data = OmzetSales.query.all()
    return jsonify([
        {'id': o.id, 'nama_sales': o.nama_sales, 'omzet_penjualan': o.omzet_penjualan,
         'tmo': o.tmo, 'total_omzet_bersih': o.total_omzet_bersih}
        for o in omzet_data
    ])

@app.route('/api/update_tmo', methods=['POST'])
@role_required(['owner'])
def api_update_tmo():
    data = request.get_json()
    nama_sales = data.get('nama_sales')
    tmo = data.get('tmo')

    if not nama_sales or tmo is None:
        return jsonify({'success': False, 'message': 'Nama Sales dan TMO wajib diisi.'}), 400

    try:
        tmo_int = int(tmo)
    except ValueError:
        return jsonify({'success': False, 'message': 'TMO harus berupa angka.'}), 400

    omzet_item = OmzetSales.query.filter_by(nama_sales=nama_sales).first()
    if omzet_item:
        omzet_item.tmo = tmo_int
        omzet_item.total_omzet_bersih = omzet_item.omzet_penjualan - tmo_int
        db.session.commit()
        return jsonify({'success': True, 'message': f"TMO untuk '{nama_sales}' berhasil diperbarui."})
    else:
        return jsonify({'success': False, 'message': f"Sales '{nama_sales}' tidak ditemukan."}), 404

@app.route('/api/histori', methods=['GET'])
@role_required(['admin_gudang', 'owner'])
def api_histori():
    jenis = request.args.get('jenis')
    dari_tanggal = request.args.get('dari_tanggal')
    sampai_tanggal = request.args.get('sampai_tanggal')
    sales = request.args.get('sales')
    customer = request.args.get('customer')
    no_inv = request.args.get('no_inv')
    supplier = request.args.get('supplier')

    # Fungsi bantu untuk ubah format tanggal dari yyyy-mm-dd ke dd-mm-yyyy
    def ubah_format_tanggal(tgl_str):
        try:
            dt = datetime.strptime(tgl_str, '%Y-%m-%d')
            return dt.strftime('%d-%m-%Y')
        except Exception:
            return tgl_str

    # Ubah format tanggal jika perlu agar sesuai filter di DB
    if dari_tanggal:
        dari_tanggal = ubah_format_tanggal(dari_tanggal)
    if sampai_tanggal:
        sampai_tanggal = ubah_format_tanggal(sampai_tanggal)

    try:
        result = []

        if jenis == 'Penjualan':
            query_header = BarangKeluarHeader.query
            if dari_tanggal:
                query_header = query_header.filter(
                    func.strftime('%d-%m-%Y', BarangKeluarHeader.tgl) >= dari_tanggal)
            if sampai_tanggal:
                query_header = query_header.filter(
                    func.strftime('%d-%m-%Y', BarangKeluarHeader.tgl) <= sampai_tanggal)
            if sales:
                query_header = query_header.filter_by(sales=sales)
            if customer:
                customer_obj = MasterCustomer.query.filter_by(nama_customer=customer).first()
                if customer_obj:
                    query_header = query_header.filter_by(id_customer=customer_obj.id)
                else:
                    return jsonify([])

            headers = query_header.all()

            for header in headers:
                details = BarangKeluarDetail.query.filter_by(no_nota=header.no_nota).all()
                for d in details:
                    result.append({
                        'id': d.id,
                        'tgl': header.tgl.strftime('%d-%m-%Y') if header.tgl else None,
                        'sales': header.sales,
                        'no_nota': header.no_nota,
                        'pembeli': header.pembeli_nama,
                        'jenis_transaksi': header.jenis_transaksi,
                        'tanggal_jatuh_tempo': header.tanggal_jatuh_tempo.strftime('%d-%m-%Y') if header.tanggal_jatuh_tempo else None,
                        'kode': d.kode_barang,
                        'merk': d.merk,
                        'nama': d.nama_barang,
                        'jumlah': d.jumlah,
                        'harga_jual': d.harga_jual
                    })

        elif jenis == 'Pembelian':
            query_header = BarangMasukHeader.query
            if dari_tanggal:
                query_header = query_header.filter(
                    func.strftime('%d-%m-%Y', BarangMasukHeader.tgl_inv) >= dari_tanggal)
            if sampai_tanggal:
                query_header = query_header.filter(
                    func.strftime('%d-%m-%Y', BarangMasukHeader.tgl_inv) <= sampai_tanggal)
            if no_inv:
                query_header = query_header.filter_by(no_inv=no_inv)
            if supplier:
                supplier_obj = MasterSupplier.query.filter_by(nama_supplier=supplier).first()
                if supplier_obj:
                    query_header = query_header.filter_by(id_supplier=supplier_obj.id)
                else:
                    return jsonify([])

            headers = query_header.all()

            for header in headers:
                details = BarangMasukDetail.query.filter_by(no_inv=header.no_inv).all()
                supplier_name = None
                if header.id_supplier:
                    supplier_obj = MasterSupplier.query.get(header.id_supplier)
                    if supplier_obj:
                        supplier_name = supplier_obj.nama_supplier

                expedisi_total = header.expedisi_total or 0
                bongkar_total = header.bongkar_total or 0

                total_qty = sum(d.jumlah for d in details) if details else 0

                for d in details:
                    qty = d.jumlah or 0
                    harga_perkarton = d.harga_perkarton or 0
                    polos_perkarton = d.polos_perkarton or 0

                    hpp_perkarton = harga_perkarton + polos_perkarton
                    if total_qty > 0:
                        hpp_perkarton += expedisi_total / total_qty + bongkar_total / total_qty

                    total_biaya_item = hpp_perkarton * qty

                    result.append({
                        'id': d.id,
                        'tgl_inv': header.tgl_inv.strftime('%d-%m-%Y') if header.tgl_inv else None,
                        'no_inv': header.no_inv,
                        'no_sj': header.no_sj,
                        'tgl_po': header.tgl_po,
                        'no_po': header.no_po,
                        'supplier': supplier_name,
                        'jenis_transaksi': header.jenis_transaksi,
                        'tanggal_jatuh_tempo': header.tanggal_jatuh_tempo.strftime('%d-%m-%Y') if header.tanggal_jatuh_tempo else None,
                        'expedisi_total': expedisi_total,
                        'bongkar_total': bongkar_total,
                        'kode': d.kode_barang,
                        'merk': d.merk,
                        'nama': d.nama_barang,
                        'jumlah': qty,
                        'harga_perkarton': harga_perkarton,
                        'polos_perkarton': polos_perkarton,
                        'hpp_perkarton': hpp_perkarton,
                        'total_biaya_item': total_biaya_item
                    })
        else:
            return jsonify({'success': False, 'message': 'Jenis histori tidak valid.'}), 400

        return jsonify(result)

    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'}), 500

@app.route('/api/penyesuaian_stok_data', methods=['GET'])
@role_required(['admin_gudang', 'owner'])
def api_penyesuaian_stok_data():
    master_barang_data = MasterBarang.query.all()
    return jsonify([
        {'kode_barang': b.kode_barang, 'merk': b.merk, 'nama_barang': b.nama_barang}
        for b in master_barang_data
    ])

@app.route('/api/get_stok_info/<string:kode_barang>', methods=['GET'])
@role_required(['admin_gudang', 'owner'])
def api_get_stok_info(kode_barang):
    with app.app_context():
        update_stok_barang_db()
    stok_item = StokBarang.query.filter_by(kode_barang=kode_barang).first()
    if stok_item:
        return jsonify({
            'nama_barang': stok_item.nama_barang,
            'stok_saat_ini': stok_item.sisa
        })
    else:
        master_item = MasterBarang.query.filter_by(kode_barang=kode_barang).first()
        if master_item:
            return jsonify({
                'nama_barang': master_item.nama_barang,
                'stok_saat_ini': master_item.stok_awal or 0
            })
        return jsonify({'nama_barang': '', 'stok_saat_ini': 0}), 404

@app.route('/api/penyesuaian_stok', methods=['POST'])
@role_required(['admin_gudang', 'owner'])
def api_penyesuaian_stok():
    data = request.get_json()
    kode = data.get('kode_barang')
    nama_barang = data.get('nama_barang')
    jumlah_penyesuaian = data.get('jumlah_penyesuaian')
    keterangan = data.get('keterangan')

    if not kode or jumlah_penyesuaian is None:
        return jsonify({'success': False, 'message': 'Kode Barang dan Jumlah Penyesuaian wajib diisi.'}), 400

    try:
        jumlah_penyesuaian = int(jumlah_penyesuaian)
    except ValueError:
        return jsonify({'success': False, 'message': 'Jumlah Penyesuaian harus berupa angka.'}), 400

    new_log = PenyesuaianStokLog(
        tanggal=today_str(),
        jam=now_str(),
        kode_barang=kode,
        nama_barang=nama_barang,
        jumlah_penyesuaian=jumlah_penyesuaian,
        keterangan=keterangan
    )
    db.session.add(new_log)
    db.session.commit()
    with app.app_context():
        update_stok_barang_db()

    return jsonify({'success': True, 'message': f"Stok barang '{nama_barang}' berhasil disesuaikan."})

@app.route('/api/penyesuaian_stok_log', methods=['GET'])
@role_required(['admin_gudang', 'owner'])
def api_penyesuaian_stok_log():
    kode_filter = request.args.get('kode_barang')
    query = PenyesuaianStokLog.query
    if kode_filter:
        query = query.filter_by(kode_barang=kode_filter)

    log_data = query.order_by(PenyesuaianStokLog.tanggal.desc(), PenyesuaianStokLog.jam.desc()).all()
    return jsonify([
        {'id': log.id, 'tanggal': log.tanggal, 'jam': log.jam, 'kode_barang': log.kode_barang,
         'nama_barang': log.nama_barang, 'jumlah_penyesuaian': log.jumlah_penyesuaian, 'keterangan': log.keterangan}
        for log in log_data
    ])

@app.route('/api/operasional', methods=['GET', 'POST'])
@role_required(['admin_gudang', 'owner'])
def api_operasional():
    if request.method == 'POST':
        if get_user_role() not in ['admin_gudang', 'owner']:
            return jsonify({'success': False, 'message': 'Anda tidak memiliki izin untuk menambah data operasional.'}), 403

        data = request.get_json()
        tanggal = data.get('tanggal')
        kategori = data.get('kategori')
        keterangan = data.get('keterangan')
        nominal = data.get('nominal')

        if not tanggal or not kategori or not keterangan or nominal is None:
            return jsonify({'success': False, 'message': 'Semua field wajib diisi.'}), 400

        try:
            nominal = int(nominal)
        except ValueError:
            return jsonify({'success': False, 'message': 'Nominal harus berupa angka.'}), 400

        new_operasional = Operasional(
            tanggal=tanggal,
            kategori=kategori,
            keterangan=keterangan,
            nominal=nominal
        )
        db.session.add(new_operasional)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Data operasional berhasil ditambahkan.'})

    else:
        if not is_logged_in():
            return jsonify({'success': False, 'message': 'Anda harus login untuk melihat data operasional.'}), 401
        operasional_data = Operasional.query.all()
        return jsonify([
            {
                'id': op.id,
                'tanggal': op.tanggal,
                'kategori': op.kategori,
                'keterangan': op.keterangan,
                'nominal': op.nominal
            }
            for op in operasional_data
        ])

@app.route('/api/operasional/<int:id>', methods=['DELETE'])
@role_required(['owner'])
def api_delete_operasional(id):
    if get_user_role() != 'owner':
        return jsonify({'success': False, 'message': 'Anda tidak memiliki izin untuk menghapus data operasional.'}), 403
    try:
        operasional = Operasional.query.get(id)
        if not operasional:
            return jsonify({'success': False, 'message': 'Data operasional tidak ditemukan.'}), 404

        db.session.delete(operasional)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Data operasional berhasil dihapus.'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Gagal menghapus data: {str(e)}'}), 500

@app.route('/export_operasional_excel', methods=['POST'])
@role_required(['owner'])
def export_operasional_excel():
    operasional_data_json = request.form.get('operasional_data')

    if not operasional_data_json:
        return "No data to export", 400

    operasional_data = json.loads(operasional_data_json)

    wb = Workbook()
    if "Sheet" in wb.sheetnames:
        wb.remove(wb["Sheet"])

    ws = wb.create_sheet(title="Operasional")
    cols = ["Tanggal", "Kategori", "Keterangan", "Nominal"]
    ws.append(cols)

    for row_data in operasional_data:
        ws.append([
            row_data.get('tanggal'),
            row_data.get('kategori'),
            row_data.get('keterangan'),
            row_data.get('nominal')
        ])

    for col_idx, column in enumerate(cols, 1):
        max_length = 0
        for cell in ws[get_column_letter(col_idx)]:
            try:
                if cell.value is not None and len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        ws.column_dimensions[get_column_letter(col_idx)].width = max_length + 2

    filename = f"Operasional_{datetime.now().strftime('%d%m%y_%H%M%S')}.xlsx"

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return send_file(output, download_name=filename, as_attachment=True, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.route('/export_histori_excel', methods=['POST'])
@role_required(['admin_gudang', 'owner'])
def export_histori_excel():
    histori_data_json = request.form.get('histori_data')
    histori_type = request.form.get('histori_type')
    dari_tanggal_str = request.form.get('dari_tanggal')
    sampai_tanggal_str = request.form.get('sampai_tanggal')
    sales_filter = request.form.get('sales_filter')
    customer_filter = request.form.get('customer_filter') # NEW
    supplier_filter = request.form.get('supplier_filter') # NEW

    if not histori_data_json:
        return "No data to export", 400

    histori_data = json.loads(histori_data_json)

    wb = Workbook()
    if "Sheet" in wb.sheetnames:
        wb.remove(wb["Sheet"])

    ws = wb.create_sheet(title=histori_type)

    # Define headers based on histori_type
    if histori_type == 'Penjualan':
        headers = ["Tgl", "Sales", "No Nota", "Pembeli", "Jenis Transaksi", "Jatuh Tempo", "Kode", "Merk", "Nama", "Jumlah", "Harga Jual", "Total Jual"] # MODIFIED
    elif histori_type == 'Pembelian':
        headers = ["Tgl INV", "No INV", "No SJ", "Tgl PO", "No PO", "Supplier", "Jenis Transaksi", "Jatuh Tempo", "Expedisi", "Bongkar", "Kode", "Merk", "Nama", "Qty", "Harga/Karton", "Polos/Karton", "HPP/Karton", "Total Biaya Item"] # MODIFIED
    else:
        headers = []

    ws.append(headers)

    grand_total_omzet = 0 # Initialize grand total for Penjualan
    grand_total_pembelian = 0 # Initialize grand total for Pembelian

    for row_data in histori_data:
        if histori_type == 'Penjualan':
            jumlah = row_data.get('jumlah', 0)
            harga_jual = row_data.get('harga_jual', 0)

            # Ensure jumlah and harga_jual are numbers for calculation
            try:
                jumlah = int(jumlah)
            except (ValueError, TypeError):
                jumlah = 0
            try:
                harga_jual = int(harga_jual)
            except (ValueError, TypeError):
                harga_jual = 0

            total_jual_per_item = jumlah * harga_jual
            grand_total_omzet += total_jual_per_item

            ws.append([
                row_data.get('tgl'),
                row_data.get('sales'),
                row_data.get('no_nota'),
                row_data.get('pembeli'),
                row_data.get('jenis_transaksi'), # NEW
                row_data.get('tanggal_jatuh_tempo'), # NEW
                row_data.get('kode'),
                row_data.get('merk'),
                row_data.get('nama'),
                jumlah,
                harga_jual,
                total_jual_per_item # Add Total Jual per item
            ])
        elif histori_type == 'Pembelian':
            qty = row_data.get('jumlah', 0)
            harga_perkarton = row_data.get('harga_perkarton', 0)
            polos_perkarton = row_data.get('polos_perkarton', 0)

            try:
                qty = int(qty)
            except (ValueError, TypeError):
                qty = 0
            try:
                harga_perkarton = int(harga_perkarton)
            except (ValueError, TypeError):
                harga_perkarton = 0
            try:
                polos_perkarton = int(polos_perkarton)
            except (ValueError, TypeError):
                polos_perkarton = 0

            hpp_perkarton = harga_perkarton + polos_perkarton + (row_data.get('expedisi_total', 0) or 0) / max(qty,1) + (row_data.get('bongkar_total', 0) or 0) / max(qty,1)
            total_biaya_item = hpp_perkarton * qty

            grand_total_pembelian += total_biaya_item

            ws.append([
                row_data.get('tgl'),
                row_data.get('no_inv'),
                row_data.get('no_sj'),
                row_data.get('tgl_po'), # NEW
                row_data.get('no_po'), # NEW
                row_data.get('supplier'), # NEW
                row_data.get('jenis_transaksi'), # NEW
                row_data.get('tanggal_jatuh_tempo'), # NEW
                row_data.get('expedisi_total'), # NEW
                row_data.get('bongkar_total'), # NEW
                row_data.get('kode'),
                row_data.get('merk'),
                row_data.get('nama'),
                qty,
                harga_perkarton,
                polos_perkarton,
                hpp_perkarton,
                total_biaya_item
            ])

    # Add Grand Total row for Penjualan
    if histori_type == 'Penjualan':
        # Add an empty row for spacing
        ws.append([])
        # Add the Grand Total row
        grand_total_row = ['', '', '', '', '', '', 'Grand Total', '', '', '', '', grand_total_omzet]
        ws.append(grand_total_row)
    elif histori_type == 'Pembelian':
        ws.append([]) # Empty row for spacing
        ws.append(['', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 'TOTAL PEMBELIAN', grand_total_pembelian])

    # Auto-adjust column widths
    for col_idx, column in enumerate(headers, 1):
        max_length = 0
        for cell in ws[get_column_letter(col_idx)]:
            try:
                if cell.value is not None:
                    cell_length = len(str(cell.value))
                    if cell_length > max_length:
                        max_length = cell_length
            except:
                pass
        ws.column_dimensions[get_column_letter(col_idx)].width = max_length + 2

    filename_parts = [histori_type]
    if histori_type == 'Penjualan' and sales_filter:
        filename_parts.append(f"[{sales_filter}]")
    if histori_type == 'Penjualan' and customer_filter:
        filename_parts.append(f"[Cust_{customer_filter}]")
    if histori_type == 'Pembelian' and supplier_filter:
        filename_parts.append(f"[Supp_{supplier_filter}]")

    formatted_dari_tgl = ""
    formatted_sampai_tgl = ""
    try:
        if dari_tanggal_str:
            formatted_dari_tgl = datetime.strptime(dari_tanggal_str, '%Y-%m-%d').strftime('%d%m%y')
        if sampai_tanggal_str:
            formatted_sampai_tgl = datetime.strptime(sampai_tanggal_str, '%Y-%m-%d').strftime('%d%m%y')
    except ValueError:
        pass

    if formatted_dari_tgl and formatted_sampai_tgl:
        filename_parts.append(f"{formatted_dari_tgl} sd {formatted_sampai_tgl}")
    elif formatted_dari_tgl:
        filename_parts.append(f"{formatted_dari_tgl}")
    elif formatted_sampai_tgl:
        filename_parts.append(f"{formatted_sampai_tgl}")

    filename = "_".join(filename_parts) + ".xlsx"
    filename = filename.replace(" ", "_")

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return send_file(output, download_name=filename, as_attachment=True, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.route('/api/master_kendaraan', methods=['GET', 'POST'])
@role_required(['owner', 'admin_gudang'])
def api_master_kendaraan():
    if request.method == 'POST':
        if get_user_role() not in ['owner', 'admin_gudang']:
            return jsonify({'success': False, 'message': 'Anda tidak memiliki izin untuk menambah kendaraan.'}), 403

        data = request.get_json()
        no_polisi = data.get('no_polisi')
        jenis_kendaraan = data.get('jenis_kendaraan')
        tgl_her_1_tahun = data.get('tgl_her_1_tahun')
        tgl_her_5_tahun = data.get('tgl_her_5_tahun')
        tgl_kir = data.get('tgl_kir')

        if not no_polisi or not jenis_kendaraan:
            return jsonify({'success': False, 'message': 'No Polisi dan Jenis Kendaraan wajib diisi.'}), 400

        existing_kendaraan = MasterKendaraan.query.filter_by(no_polisi=no_polisi).first()
        if existing_kendaraan:
            return jsonify({'success': False, 'message': f"Kendaraan dengan No Polisi '{no_polisi}' sudah ada."}), 409

        new_kendaraan = MasterKendaraan(
            no_polisi=no_polisi,
            jenis_kendaraan=jenis_kendaraan,
            tgl_her_1_tahun=tgl_her_1_tahun,
            tgl_her_5_tahun=tgl_her_5_tahun,
            tgl_kir=tgl_kir
        )
        db.session.add(new_kendaraan)
        db.session.commit()
        return jsonify({'success': True, 'message': f"Kendaraan '{no_polisi}' berhasil ditambahkan."})
    else:
        kendaraan_data = MasterKendaraan.query.all()
        return jsonify([
            {
                'id': k.id,
                'no_polisi': k.no_polisi,
                'jenis_kendaraan': k.jenis_kendaraan,
                'tgl_her_1_tahun': k.tgl_her_1_tahun,
                'tgl_her_5_tahun': k.tgl_her_5_tahun,
                'tgl_kir': k.tgl_kir,
                'status': k.status
            }
            for k in kendaraan_data
        ])

@app.route('/api/master_kendaraan/<int:id>', methods=['DELETE'])
@role_required(['owner', 'admin_gudang'])
def api_delete_kendaraan(id):
    kendaraan = MasterKendaraan.query.get(id)
    if not kendaraan:
        return jsonify({'success': False, 'message': 'Kendaraan tidak ditemukan.'}), 404

    db.session.delete(kendaraan)
    db.session.commit()
    return jsonify({'success': True, 'message': f"Kendaraan '{kendaraan.no_polisi}' berhasil dihapus."})

@app.route('/api/kendaraan_notifications', methods=['GET'])
@role_required(['admin_gudang', 'owner'])
def api_kendaraan_notifications():
    today = datetime.today()
    notifications = []
    warning_days = 7

    kendaraan_data = MasterKendaraan.query.all()

    for k in kendaraan_data:
        if k.status != 'Aktif':
            continue

        if k.tgl_her_1_tahun:
            try:
                her_1_date = parse_date(k.tgl_her_1_tahun)
                if today <= her_1_date < today + timedelta(days=warning_days):
                    notifications.append({
                        'type': 'warning',
                        'message': f"Jatuh tempo HER 1 Tahun untuk kendaraan '{k.no_polisi}' pada {k.tgl_her_1_tahun}."
                    })
                elif her_1_date < today:
                    notifications.append({
                        'type': 'danger',
                        'message': f"HER 1 Tahun untuk kendaraan '{k.no_polisi}' sudah jatuh tempo pada {k.tgl_her_1_tahun}."
                    })
            except ValueError:
                pass

        if k.tgl_her_5_tahun:
            try:
                her_5_date = parse_date(k.tgl_her_5_tahun)
                if today <= her_5_date < today + timedelta(days=warning_days):
                    notifications.append({
                        'type': 'warning',
                        'message': f"Jatuh tempo HER 5 Tahun untuk kendaraan '{k.no_polisi}' pada {k.tgl_her_5_tahun}."
                    })
                elif her_5_date < today:
                    notifications.append({
                        'type': 'danger',
                        'message': f"HER 5 Tahun untuk kendaraan '{k.no_polisi}' sudah jatuh tempo pada {k.tgl_her_5_tahun}."
                    })
            except ValueError:
                pass

        if k.tgl_kir:
            try:
                kir_date = parse_date(k.tgl_kir)
                if today <= kir_date < today + timedelta(days=warning_days):
                    notifications.append({
                        'type': 'warning',
                        'message': f"Jatuh tempo KIR untuk kendaraan '{k.no_polisi}' pada {k.tgl_kir}."
                    })
                elif kir_date < today:
                    notifications.append({
                        'type': 'danger',
                        'message': f"KIR untuk kendaraan '{k.no_polisi}' sudah jatuh tempo pada {k.tgl_kir}."
                    })
            except ValueError:
                pass

    return jsonify(notifications)

@app.route('/api/update_kendaraan/<int:id>', methods=['PUT'])
@role_required(['owner'])
def update_kendaraan(id):
    data = request.get_json()

    kendaraan = MasterKendaraan.query.get(id)
    if not kendaraan:
        return jsonify({'success': False, 'message': 'Kendaraan tidak ditemukan.'}), 404

    if 'tgl_her_1_tahun' in data:
        kendaraan.tgl_her_1_tahun = data['tgl_her_1_tahun']

    if 'tgl_her_5_tahun' in data:
        kendaraan.tgl_her_5_tahun = data['tgl_her_5_tahun']

    if 'tgl_kir' in data:
        kendaraan.tgl_kir = data['tgl_kir']

    if 'status' in data:
        kendaraan.status = data['status']

    db.session.commit()
    return jsonify({'success': True, 'message': 'Data kendaraan berhasil diperbarui.'})

#if __name__ == '__main__':
#    app.run(debug=True)
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
