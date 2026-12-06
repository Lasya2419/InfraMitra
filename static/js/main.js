/**
 * InfraMitra - Frontend Interactive Logic
 */

document.addEventListener('DOMContentLoaded', () => {
    // 1. Mobile Navigation Toggle
    const navToggle = document.getElementById('nav-toggle-btn');
    const navMenu = document.getElementById('nav-menu');

    if (navToggle && navMenu) {
        navToggle.addEventListener('click', () => {
            navMenu.classList.toggle('active');
            const icon = navToggle.querySelector('i');
            if (navMenu.classList.contains('active')) {
                icon.classList.remove('fa-bars');
                icon.classList.add('fa-xmark');
            } else {
                icon.classList.remove('fa-xmark');
                icon.classList.add('fa-bars');
            }
        });
    }

    // 2. Photo Upload Live Preview
    const photoInput = document.getElementById('photo-input');
    const uploadBox = document.getElementById('upload-box');
    const previewContainer = document.getElementById('preview-container');
    const previewImage = document.getElementById('preview-image');
    const removePreviewBtn = document.getElementById('remove-preview-btn');

    if (photoInput && previewContainer && previewImage) {
        photoInput.addEventListener('change', function () {
            handleFileSelect(this.files[0]);
        });

        // Drag & Drop effects
        if (uploadBox) {
            ['dragenter', 'dragover'].forEach(eventName => {
                uploadBox.addEventListener(eventName, (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    uploadBox.classList.add('dragover');
                }, false);
            });

            ['dragleave', 'drop'].forEach(eventName => {
                uploadBox.addEventListener(eventName, (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    uploadBox.classList.remove('dragover');
                }, false);
            });

            uploadBox.addEventListener('drop', (e) => {
                const dt = e.dataTransfer;
                const files = dt.files;
                if (files.length > 0) {
                    photoInput.files = files;
                    handleFileSelect(files[0]);
                }
            });
        }

        // Remove preview button
        if (removePreviewBtn) {
            removePreviewBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                photoInput.value = '';
                previewImage.src = '';
                previewContainer.style.display = 'none';
                if (uploadBox) uploadBox.style.display = 'block';
            });
        }
    }

    function handleFileSelect(file) {
        if (!file) return;

        // Size validation (Max 16MB)
        if (file.size > 16 * 1024 * 1024) {
            alert('File size exceeds 16MB. Please select a smaller photo.');
            photoInput.value = '';
            return;
        }

        // Type validation
        if (!file.type.match('image.*')) {
            alert('Please select a valid image file (.jpg, .jpeg, .png, .webp).');
            photoInput.value = '';
            return;
        }

        const reader = new FileReader();
        reader.onload = (e) => {
            previewImage.src = e.target.result;
            previewContainer.style.display = 'block';
            if (uploadBox) uploadBox.style.display = 'none';
        };
        reader.readAsDataURL(file);
    }

    // 3. Location Dropdown synchronization (if manual location chosen)
    const locationSelect = document.getElementById('registered-locations-select');
    if (locationSelect) {
        locationSelect.addEventListener('change', function () {
            const selectedOpt = this.options[this.selectedIndex];
            if (selectedOpt && selectedOpt.value) {
                const facType = selectedOpt.getAttribute('data-facility-type') || 'railway';
                const facName = selectedOpt.getAttribute('data-facility-name') || '';
                const platArea = selectedOpt.getAttribute('data-platform-area') || '';
                const assetId = selectedOpt.getAttribute('data-asset-id') || '';

                const facTypeEl = document.getElementById('facility_type');
                const facNameEl = document.getElementById('facility_name');
                const platAreaEl = document.getElementById('platform_area');
                const assetIdEl = document.getElementById('asset_id');
                const locIdEl = document.getElementById('location_id');

                if (facTypeEl) facTypeEl.value = facType;
                if (facNameEl) facNameEl.value = facName;
                if (platAreaEl) platAreaEl.value = platArea;
                if (assetIdEl) assetIdEl.value = assetId;
                if (locIdEl) locIdEl.value = selectedOpt.value;
            }
        });
    }

    // 4. Form Submit Loading State
    const reportForm = document.getElementById('passenger-report-form');
    const submitBtn = document.getElementById('submit-report-btn');
    if (reportForm && submitBtn) {
        reportForm.addEventListener('submit', function (e) {
            const file = photoInput ? photoInput.files[0] : null;
            if (!file && (!previewImage || !previewImage.src)) {
                e.preventDefault();
                alert('Please upload or snap a photo of the infrastructure problem.');
                return false;
            }
            submitBtn.disabled = true;
            submitBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Submitting & Analysing with AI...';
        });
    }
});
