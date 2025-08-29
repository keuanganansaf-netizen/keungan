// Utility functions yang digunakan di seluruh aplikasi
function showToast(message, type = 'success') {
    const toastContainer = document.getElementById('toast-container');
    if (!toastContainer) return;

    const toast = document.createElement('div');
    toast.className = `toast ${type} animate-fade-in`;
    toast.innerHTML = `
        <div class="flex items-center">
            <span class="toast-icon">${type === 'success' ? '✓' : type === 'error' ? '✗' : '⚠'}</span>
            <span class="toast-message">${message}</span>
        </div>
        <button onclick="this.parentElement.remove()" class="toast-close">×</button>
    `;

    toastContainer.appendChild(toast);

    // Auto remove after 5 seconds
    setTimeout(() => {
        if (toast.parentElement) {
            toast.remove();
        }
    }, 5000);
}

function formatDate(dateString) {
    if (!dateString) return '';
    // If dateString is already in DD-MM-YYYY, split and reformat to YYYY-MM-DD for Date object
    const parts = dateString.split('-');
    let date;
    if (parts.length === 3 && parts[0].length === 2 && parts[1].length === 2 && parts[2].length === 4) {
        // Assume DD-MM-YYYY
        date = new Date(`${parts[2]}-${parts[1]}-${parts[0]}`);
    } else {
        // Assume YYYY-MM-DD or other standard format Date can parse
        date = new Date(dateString);
    }
    
    // Return in DD-MM-YYYY format
    return date.toLocaleDateString('id-ID', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric'
    });
}

function getTodayDateForInput() {
    const now = new Date();
    const year = now.getFullYear();
    const month = String(now.getMonth() + 1).padStart(2, '0');
    const day = String(now.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
}

function formatRupiah(angka) {
    if (!angka && angka !== 0) return 'Rp 0'; // Handle null, undefined, empty string
    const number = Number(angka);
    if (isNaN(number)) return 'Rp 0'; // Handle non-numeric values

    return new Intl.NumberFormat('id-ID', {
        style: 'currency',
        currency: 'IDR',
        minimumFractionDigits: 0
    }).format(number);
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

function validateNumberInput(input) {
    // Hanya allow angka dan titik untuk decimal
    input.value = input.value.replace(/[^0-9.]/g, '');
    
    // Pastikan hanya satu titik decimal
    const decimalCount = (input.value.match(/\./g) || []).length;
    if (decimalCount > 1) {
        input.value = input.value.substring(0, input.value.lastIndexOf('.'));
    }
}

// Export functions untuk digunakan di modul lain
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        showToast,
        formatDate,
        getTodayDateForInput,
        formatRupiah,
        debounce,
        validateNumberInput
    };
}

