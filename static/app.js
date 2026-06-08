// State tracking variables
let activeTab = 'dashboard';
let pollInterval = null;
let currentStatus = 'idle';
let currentLeads = []; // Keeps track of leads locally to support edits
let currentLogsCount = 0;

// DOM Elements
const navDashboard = document.getElementById('nav-dashboard');
const tabDashboard = document.getElementById('tab-dashboard');

const pipelineForm = document.getElementById('pipeline-form');
const seedDomainInput = document.getElementById('seed_domain');
const autoSendInput = document.getElementById('auto_send');
const btnStart = document.getElementById('btn-start');
const btnReset = document.getElementById('btn-reset');
const errorBanner = document.getElementById('error-banner');
const errorMessageText = document.getElementById('error-message-text');

const pipelineCard = document.getElementById('pipeline-visualization-card');
const pipelineStatusLbl = document.getElementById('pipeline-status-lbl');
const dataPanels = document.getElementById('data-panels');
const cardMetricsPlaceholder = document.getElementById('card-metrics-placeholder');
const placeholderLookalikesCount = document.getElementById('placeholder-lookalikes-count');
const placeholderProspectsCount = document.getElementById('placeholder-prospects-count');
const cardLookalikes = document.getElementById('card-lookalikes');
const cardProspects = document.getElementById('card-prospects');
const lookalikeListUl = document.getElementById('lookalike-list-ul');
const prospectsListDiv = document.getElementById('prospects-list-div');
const terminalLogs = document.getElementById('terminal-logs');
const btnClearLogs = document.getElementById('btn-clear-logs');

const checkpointCard = document.getElementById('checkpoint-card');
const checkSelectAll = document.getElementById('check-select-all');
const leadsTableTbody = document.getElementById('leads-table-tbody');
const btnSendAll = document.getElementById('btn-send-all');

const sendingProgressCard = document.getElementById('sending-progress-card');
const sendingStatusLbl = document.getElementById('sending-status-lbl');
const progressPercent = document.getElementById('progress-percent');
const progressBarFill = document.getElementById('progress-bar-fill');
const dispatchDetailsList = document.getElementById('dispatch-details-list');

const editModal = document.getElementById('edit-modal');
const editEmailForm = document.getElementById('edit-email-form');
const editLeadDomain = document.getElementById('edit-lead-domain');
const editLeadEmail = document.getElementById('edit-lead-email');
const modalLeadInfo = document.getElementById('modal-lead-info');
const modalCompanyInfo = document.getElementById('modal-company-info');
const editSubjectInput = document.getElementById('edit-subject');
const editBodyInput = document.getElementById('edit-body');
const btnModalClose = document.getElementById('btn-modal-close');
const btnModalCancel = document.getElementById('btn-modal-cancel');







// Start pipeline submission
pipelineForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const domain = seedDomainInput.value.trim();
    if (!domain) return;

    hideError();
    setButtonLoading(true);

    try {
        const response = await fetch('/api/run', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                seed_domain: domain,
                auto_send: autoSendInput ? autoSendInput.checked : false 
            })
        });
        
        const data = await response.json();
        
        if (!response.ok) {
            showError(data.error || 'Failed to start pipeline');
            setButtonLoading(false);
            return;
        }

        // Success - clean layout and start polling
        pipelineCard.style.display = 'block';
        dataPanels.style.display = 'flex';
        checkpointCard.style.display = 'none';
        sendingProgressCard.style.display = 'none';
        btnReset.style.display = 'none';
        
        // Reset local status and count
        currentLogsCount = 0;
        terminalLogs.innerHTML = '<div class="terminal-line system-msg">Starting pipeline run...</div>';
        
        startPolling();
    } catch (err) {
        showError('Network error connecting to backend');
        setButtonLoading(false);
    }
});

// Reset pipeline logic
btnReset.addEventListener('click', async () => {
    try {
        const res = await fetch('/api/reset', { method: 'POST' });
        if (res.ok) {
            pipelineForm.reset();
            pipelineCard.style.display = 'none';
            dataPanels.style.display = 'flex';
            checkpointCard.style.display = 'none';
            sendingProgressCard.style.display = 'none';
            btnReset.style.display = 'none';
            btnStart.style.display = 'inline-flex';
            seedDomainInput.disabled = false;
            setButtonLoading(false);
            stopPolling();
            hideError();
        }
    } catch (err) {
        showError('Failed to reset pipeline');
    }
});

// Clearing log console
btnClearLogs.addEventListener('click', () => {
    terminalLogs.innerHTML = '<div class="terminal-line system-msg">Console logs cleared.</div>';
});

// Polling core logic
function startPolling() {
    if (pollInterval) clearInterval(pollInterval);
    pollStatus(); // Initial fetch
    pollInterval = setInterval(pollStatus, 1500);
}

function stopPolling() {
    if (pollInterval) {
        clearInterval(pollInterval);
        pollInterval = null;
    }
}

async function pollStatus() {
    try {
        const response = await fetch('/api/status');
        if (!response.ok) return;
        const state = await response.json();
        
        currentStatus = state.status;
        updateUIState(state);
        
        // Decide whether to stop polling
        if (state.status === 'idle' || state.status === 'waiting_for_approval' || state.status === 'completed' || state.status === 'failed') {
            stopPolling();
            setButtonLoading(false);
        }
    } catch (err) {
        console.error('Polling failed:', err);
    }
}

// Updating dashboard view based on backend state
function updateUIState(state) {
    // Update badge status
    pipelineStatusLbl.textContent = state.status.toUpperCase();
    
    // Update placeholder counts
    if (placeholderLookalikesCount) {
        placeholderLookalikesCount.textContent = state.lookalikes ? state.lookalikes.length : 0;
    }
    if (placeholderProspectsCount) {
        placeholderProspectsCount.textContent = state.prospects ? state.prospects.length : 0;
    }
    
    // Keep metrics placeholder visibility active at all times
    if (cardMetricsPlaceholder) {
        cardMetricsPlaceholder.style.display = 'block';
    }
    
    // Show/hide and disable/enable elements based on status
    if (state.status === 'idle') {
        pipelineStatusLbl.className = 'pipeline-status-badge badge-idle';
        seedDomainInput.disabled = false;
        btnStart.style.display = 'inline-flex';
        btnReset.style.display = 'none';
        setButtonLoading(false);
    } else if (state.status === 'running') {
        pipelineStatusLbl.className = 'pipeline-status-badge badge-running';
        pipelineCard.style.display = 'block';
        dataPanels.style.display = 'flex';
        seedDomainInput.disabled = true;
        btnStart.style.display = 'inline-flex';
        btnReset.style.display = 'none';
    } else if (state.status === 'waiting_for_approval') {
        pipelineStatusLbl.className = 'pipeline-status-badge badge-checkpoint';
        pipelineCard.style.display = 'block';
        dataPanels.style.display = 'flex';
        seedDomainInput.disabled = true;
        btnStart.style.display = 'none';
        btnReset.style.display = 'inline-flex';
        setButtonLoading(false);
    } else if (state.status === 'sending') {
        pipelineStatusLbl.className = 'pipeline-status-badge badge-running';
        pipelineCard.style.display = 'block';
        dataPanels.style.display = 'flex';
        checkpointCard.style.display = 'none';
        sendingProgressCard.style.display = 'block';
        seedDomainInput.disabled = true;
        btnStart.style.display = 'none';
        btnReset.style.display = 'none';
    } else if (state.status === 'completed') {
        pipelineStatusLbl.className = 'pipeline-status-badge badge-completed';
        seedDomainInput.disabled = true;
        btnStart.style.display = 'none';
        btnReset.style.display = 'inline-flex';
    } else if (state.status === 'failed') {
        pipelineStatusLbl.className = 'pipeline-status-badge badge-failed';
        seedDomainInput.disabled = true;
        btnStart.style.display = 'none';
        btnReset.style.display = 'inline-flex';
        if (state.error_message) {
            showError(state.error_message);
        }
    }

    // 1. Update pipeline stage elements
    const stage = state.current_stage;
    for (let i = 1; i <= 4; i++) {
        const stepEl = document.getElementById(`step-${i}`);
        const connectorEl = document.getElementById(`connector-${i}`);
        const statusText = stepEl.querySelector('.step-status');
        
        stepEl.className = 'flow-step';
        if (connectorEl) connectorEl.className = 'flow-connector';

        if (stage > i) {
            // Stage completed
            stepEl.classList.add('completed');
            statusText.textContent = 'Done';
            if (connectorEl) connectorEl.classList.add('completed');
        } else if (stage === i) {
            // Stage active
            stepEl.classList.add('active');
            statusText.textContent = 'Running';
            if (connectorEl) connectorEl.classList.add('active');
        } else {
            statusText.textContent = 'Pending';
        }
    }

    // 2. Stream log lines
    if (state.logs && state.logs.length > currentLogsCount) {
        const newLogs = state.logs.slice(currentLogsCount);
        newLogs.forEach(log => {
            const line = document.createElement('div');
            line.className = `terminal-line ${log.type}`;
            line.innerHTML = `<span class="timestamp">[${log.timestamp}]</span>${escapeHTML(log.message)}`;
            terminalLogs.appendChild(line);
        });
        currentLogsCount = state.logs.length;
        terminalLogs.scrollTop = terminalLogs.scrollHeight; // Auto scroll
    }

    // 3. Render lookalikes lists
    if (state.lookalikes && state.lookalikes.length > 0) {
        cardLookalikes.style.display = 'block';
        lookalikeListUl.innerHTML = '';
        state.lookalikes.forEach(domain => {
            const li = document.createElement('li');
            li.textContent = domain;
            lookalikeListUl.appendChild(li);
        });
    } else {
        cardLookalikes.style.display = 'none';
    }

    // 4. Render prospects cards
    if (state.prospects && state.prospects.length > 0) {
        cardProspects.style.display = 'block';
        prospectsListDiv.innerHTML = '';
        state.prospects.forEach(p => {
            const card = document.createElement('div');
            card.className = 'prospect-card';
            card.innerHTML = `
                <div class="prospect-info">
                    <h4>${escapeHTML(p.name)}</h4>
                    <p>${escapeHTML(p.title)}</p>
                    <p class="company-lbl">${escapeHTML(p.company_name)}</p>
                </div>
                <a href="${p.linkedin_url}" target="_blank" class="prospect-link" title="LinkedIn Profile"><i class="fa-brands fa-linkedin"></i></a>
            `;
            prospectsListDiv.appendChild(card);
        });
    } else {
        cardProspects.style.display = 'none';
    }

    // 5. Render Checklist table
    if (state.status === 'waiting_for_approval') {
        checkpointCard.style.display = 'block';
        
        // Sync local leads array with state leads
        if (currentLeads.length === 0 && state.leads_to_review) {
            currentLeads = JSON.parse(JSON.stringify(state.leads_to_review)); // deep clone
            renderLeadsTable();
        }
    } else {
        checkpointCard.style.display = 'none';
        if (state.status !== 'sending' && state.status !== 'completed') {
            currentLeads = [];
        }
    }

    // 6. Render Sending progress layout
    if (state.status === 'sending' || (state.status === 'completed' && state.final_leads && state.final_leads.length > 0)) {
        sendingProgressCard.style.display = 'block';
        checkpointCard.style.display = 'none';
        
        const finalLeads = state.final_leads || [];
        const total = state.leads_to_review ? state.leads_to_review.length : 0;
        const processed = finalLeads.length;
        
        const percent = total > 0 ? Math.round((processed / total) * 100) : 0;
        progressPercent.textContent = `${percent}%`;
        progressBarFill.style.width = `${percent}%`;
        
        sendingStatusLbl.textContent = state.status.toUpperCase();
        sendingStatusLbl.className = 'pipeline-status-badge';
        if (state.status === 'completed') {
            sendingStatusLbl.classList.add('badge-completed');
        } else {
            sendingStatusLbl.classList.add('badge-running');
        }
        
        dispatchDetailsList.innerHTML = '';
        finalLeads.forEach(lead => {
            const item = document.createElement('div');
            item.className = `dispatch-item ${lead.send_status}`;
            
            let icon = '<i class="fa-solid fa-spinner fa-spin"></i>';
            if (lead.send_status === 'sent') icon = '<i class="fa-solid fa-circle-check"></i>';
            else if (lead.send_status === 'failed') icon = '<i class="fa-solid fa-circle-xmark"></i>';
            else if (lead.send_status === 'skipped') icon = '<i class="fa-solid fa-circle-minus"></i>';
            
            item.innerHTML = `
                <span>${icon} ${escapeHTML(lead.name)} (${escapeHTML(lead.email)})</span>
                <strong>${lead.send_status.toUpperCase()}</strong>
            `;
            dispatchDetailsList.appendChild(item);
        });
        dispatchDetailsList.scrollTop = dispatchDetailsList.scrollHeight;
    }
}

// Rendering the checklist approval table
function renderLeadsTable() {
    leadsTableTbody.innerHTML = '';
    
    if (currentLeads.length === 0) {
        leadsTableTbody.innerHTML = '<tr><td colspan="6" class="text-center">No leads available for review.</td></tr>';
        return;
    }

    currentLeads.forEach((lead, idx) => {
        const tr = document.createElement('tr');
        if (lead.action === 'skip') {
            tr.classList.add('skipped');
        }
        
        const isChecked = lead.action !== 'skip' ? 'checked' : '';
        
        tr.innerHTML = `
            <td><input type="checkbox" class="lead-select" data-idx="${idx}" ${isChecked}></td>
            <td>
                <div class="lead-primary-cell">${escapeHTML(lead.name)}</div>
                <div class="lead-meta-cell"><a href="${lead.linkedin_url}" target="_blank" style="color: inherit;"><i class="fa-brands fa-linkedin"></i> LinkedIn</a></div>
            </td>
            <td>
                <div class="lead-primary-cell">${escapeHTML(lead.company_name)}</div>
                <div class="lead-meta-cell">${escapeHTML(lead.title)}</div>
            </td>
            <td>${escapeHTML(lead.email)}</td>
            <td>
                <div class="lead-subject-cell" title="${escapeHTML(lead.email_copy?.subject || '')}">
                    ${escapeHTML(lead.email_copy?.subject || 'No Copy Generated')}
                </div>
            </td>
            <td>
                <div class="actions-cell-wrapper">
                    <button class="btn btn-secondary btn-text-icon btn-edit-lead" data-idx="${idx}" title="Edit Email Copy"><i class="fa-solid fa-pen-to-square"></i></button>
                    ${lead.action === 'skip' ? '<span class="badge-skipped">Skipped</span>' : ''}
                </div>
            </td>
        `;
        leadsTableTbody.appendChild(tr);
    });

    // Wire up checkbox toggles
    document.querySelectorAll('.lead-select').forEach(cb => {
        cb.addEventListener('change', (e) => {
            const idx = parseInt(e.target.dataset.idx);
            currentLeads[idx].action = e.target.checked ? 'send' : 'skip';
            renderLeadsTable();
        });
    });

    // Wire up edit buttons
    document.querySelectorAll('.btn-edit-lead').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const idx = parseInt(e.currentTarget.dataset.idx);
            openEditModal(idx);
        });
    });
}

// Select-all checkbox
checkSelectAll.addEventListener('change', (e) => {
    const isChecked = e.target.checked;
    currentLeads.forEach(lead => {
        lead.action = isChecked ? 'send' : 'skip';
    });
    renderLeadsTable();
});

// Modal Close Triggers
btnModalClose.addEventListener('click', closeEditModal);
btnModalCancel.addEventListener('click', closeEditModal);

function openEditModal(idx) {
    const lead = currentLeads[idx];
    editLeadDomain.value = lead.domain;
    editLeadEmail.value = lead.email;
    modalLeadInfo.textContent = `${lead.name} (${lead.email})`;
    modalCompanyInfo.textContent = lead.company_name;
    editSubjectInput.value = lead.email_copy.subject;
    editBodyInput.value = lead.email_copy.body;
    
    editModal.style.display = 'flex';
}

function closeEditModal() {
    editModal.style.display = 'none';
}

// Edit email submit
editEmailForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const domain = editLeadDomain.value;
    const email = editLeadEmail.value;
    const subject = editSubjectInput.value.trim();
    const body = editBodyInput.value.trim();

    try {
        const res = await fetch('/api/edit_lead', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ domain, email, subject, body })
        });
        
        if (res.ok) {
            // Update local state copy
            const lead = currentLeads.find(l => l.domain === domain && l.email === email);
            if (lead) {
                lead.email_copy.subject = subject;
                lead.email_copy.body = body;
            }
            renderLeadsTable();
            closeEditModal();
        } else {
            alert('Failed to save edits');
        }
    } catch (err) {
        alert('Network error saving edits');
    }
});

// Approve & sending initiation
btnSendAll.addEventListener('click', async () => {
    // Collect all leads along with their designated action (send/skip)
    const approvedLeadsPayload = currentLeads.map(lead => ({
        ...lead,
        action: lead.action || 'send'
    }));

    try {
        const response = await fetch('/api/approve', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ leads: approvedLeadsPayload })
        });
        
        if (response.ok) {
            checkpointCard.style.display = 'none';
            sendingProgressCard.style.display = 'block';
            startPolling(); // Poll sending progress
        } else {
            const data = await response.json();
            alert(data.error || 'Failed to approve email queue');
        }
    } catch (err) {
        alert('Network connection error approving outreach');
    }
});



// Utility Helper functions
function setButtonLoading(loading) {
    if (loading) {
        btnStart.classList.add('loading');
        btnStart.disabled = true;
    } else {
        btnStart.classList.remove('loading');
        btnStart.disabled = false;
    }
}

function showError(msg) {
    errorMessageText.textContent = msg;
    errorBanner.style.display = 'flex';
}

function hideError() {
    errorBanner.style.display = 'none';
}

function escapeHTML(str) {
    if (!str) return '';
    return str
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

// Poll status immediately in case there's an ongoing run
pollStatus();
if (currentStatus === 'running' || currentStatus === 'sending') {
    startPolling();
}
