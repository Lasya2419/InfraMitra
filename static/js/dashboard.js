/**
 * InfraMitra - Admin Dashboard JavaScript & Chart.js Visualizations
 */

document.addEventListener('DOMContentLoaded', () => {
    // 1. Initialize Chart.js Graphics if container exists
    initDashboardCharts();

    // 2. Setup Report Action Modal Handlers
    initReportModal();
});

function initDashboardCharts() {
    const categoryCanvas = document.getElementById('categoryChart');
    const statusCanvas = document.getElementById('statusChart');

    // Forest & Copper Chart Palette
    const forestCopperPalette = [
        '#173B32', // Primary Forest Green
        '#2E7D63', // Secondary Jade Green
        '#E2A23B', // Accent Muted Gold
        '#B85C38', // Terracotta Accent
        '#40524B', // Forest Charcoal Slate
        '#8C3F22'  // Deep Terracotta
    ];

    if (categoryCanvas && window.dashboardData) {
        const catData = window.dashboardData.categories || [];
        const labels = catData.map(c => c.reported_category.replace('or ', ''));
        const counts = catData.map(c => c.count);

        new Chart(categoryCanvas, {
            type: 'doughnut',
            data: {
                labels: labels.length ? labels : ['No Data'],
                datasets: [{
                    data: counts.length ? counts : [0],
                    backgroundColor: forestCopperPalette,
                    borderWidth: 2,
                    borderColor: '#FAF7F0'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            boxWidth: 12,
                            color: '#1E2925',
                            font: { size: 11, family: "'Inter', sans-serif" }
                        }
                    }
                },
                cutout: '65%'
            }
        });
    }

    if (statusCanvas && window.dashboardData) {
        const statData = window.dashboardData.statuses || [];
        const statusMap = { 'Pending': 0, 'In Progress': 0, 'Resolved': 0 };
        statData.forEach(s => { statusMap[s.status] = s.count; });

        new Chart(statusCanvas, {
            type: 'bar',
            data: {
                labels: ['Pending', 'In Progress', 'Resolved'],
                datasets: [{
                    label: 'Report Count',
                    data: [statusMap['Pending'], statusMap['In Progress'], statusMap['Resolved']],
                    backgroundColor: ['#E2A23B', '#2E7D63', '#173B32'],
                    borderColor: ['#BD8124', '#205B48', '#0E2721'],
                    borderWidth: 1.5,
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    x: {
                        grid: { display: false },
                        ticks: {
                            color: '#40524B',
                            font: { family: "'Inter', sans-serif", weight: '600' }
                        }
                    },
                    y: {
                        beginAtZero: true,
                        ticks: {
                            stepSize: 1,
                            precision: 0,
                            color: '#6B7C75',
                            font: { family: "'Inter', sans-serif" }
                        },
                        grid: {
                            color: 'rgba(223, 216, 200, 0.6)'
                        }
                    }
                }
            }
        });
    }
}

function initReportModal() {
    const modal = document.getElementById('report-action-modal');
    if (!modal) return;

    const closeBtn = document.getElementById('modal-close-btn');
    const cancelBtn = document.getElementById('modal-cancel-btn');

    const closeModal = () => {
        modal.classList.remove('active');
    };

    if (closeBtn) closeBtn.addEventListener('click', closeModal);
    if (cancelBtn) cancelBtn.addEventListener('click', closeModal);

    modal.addEventListener('click', (e) => {
        if (e.target === modal) closeModal();
    });

    // Attach click listeners to "Inspect & Update" buttons
    const inspectBtns = document.querySelectorAll('.inspect-report-btn');
    inspectBtns.forEach(btn => {
        btn.addEventListener('click', function () {
            const reportData = JSON.parse(this.getAttribute('data-report'));
            openReportModal(reportData);
        });
    });
}

function openReportModal(report) {
    const modal = document.getElementById('report-action-modal');
    if (!modal) return;

    // Fill form action URL
    const updateForm = document.getElementById('modal-update-form');
    if (updateForm) {
        updateForm.action = `/admin/report/${report.report_id}/update-status`;
    }

    // Populate Fields
    document.getElementById('modal-report-id').textContent = report.report_id;
    document.getElementById('modal-location-text').textContent = `${report.facility_name} - ${report.platform_area} (${report.asset_id})`;
    document.getElementById('modal-location-id').textContent = report.location_id;
    document.getElementById('modal-created-at').textContent = report.created_at;
    document.getElementById('modal-reported-category').textContent = report.reported_category;
    document.getElementById('modal-severity').textContent = report.severity;
    document.getElementById('modal-description').textContent = report.description || 'No additional description provided.';

    // Photos
    const photoImg = document.getElementById('modal-photo-img');
    if (photoImg) photoImg.src = `/static/${report.photo_path}`;

    const afterPhotoContainer = document.getElementById('modal-after-photo-container');
    const afterPhotoImg = document.getElementById('modal-after-photo-img');
    if (report.after_photo_path && afterPhotoContainer && afterPhotoImg) {
        afterPhotoImg.src = `/static/${report.after_photo_path}`;
        afterPhotoContainer.style.display = 'block';
    } else if (afterPhotoContainer) {
        afterPhotoContainer.style.display = 'none';
    }

    // AI Prediction & Confidence
    const aiBox = document.getElementById('modal-ai-box');
    const aiCategory = document.getElementById('modal-ai-category');
    const aiConfidence = document.getElementById('modal-ai-confidence');
    const aiUncertain = document.getElementById('modal-ai-uncertain');

    if (report.predicted_category) {
        aiBox.style.display = 'block';
        aiCategory.textContent = report.predicted_category;
        const confPct = Math.round(report.confidence * 100);
        aiConfidence.textContent = `${confPct}%`;

        if (report.is_uncertain) {
            aiUncertain.style.display = 'inline-block';
        } else {
            aiUncertain.style.display = 'none';
        }
    } else {
        aiBox.style.display = 'none';
    }

    // Editable status & priority selects
    const statusSelect = document.getElementById('modal-status-select');
    if (statusSelect) statusSelect.value = report.status;

    const prioritySelect = document.getElementById('modal-priority-select');
    if (prioritySelect) prioritySelect.value = report.priority;

    const categorySelect = document.getElementById('modal-category-select');
    if (categorySelect) categorySelect.value = report.reported_category;

    // Duplicates alert
    const duplicateBox = document.getElementById('modal-duplicates-box');
    if (duplicateBox) {
        if (report.is_duplicate) {
            duplicateBox.style.display = 'block';
            document.getElementById('modal-duplicate-parent').textContent = report.duplicate_of || 'Earlier issue at same tap';
        } else {
            duplicateBox.style.display = 'none';
        }
    }

    modal.classList.add('active');
}
