/* License screen (shown when no valid license is installed) and the Settings → License panel */
'use strict';

function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(text).then(() => toast('Copied to clipboard', 'success', '', 1500));
  }
  const ta = document.createElement('textarea');
  ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
  document.body.appendChild(ta); ta.select();
  try { document.execCommand('copy'); toast('Copied to clipboard', 'success', '', 1500); } catch (e) { toast('Select the text and copy it.', 'warning'); }
  ta.remove();
  return Promise.resolve();
}

function licenseDetailsHtml(st) {
  const p = st.payload || {};
  return `<div class="kv">
      <div>Status</div><div>${st.valid ? `<span class="badge success">${icon('checkCircle', '')} Valid</span>` : `<span class="badge danger">${icon('xCircle', '')} Not valid</span>`}</div>
      ${st.payload ? `<div>License ID</div><div class="mono">${esc(p.license_id)}</div>
      <div>Licensed ERPNext URL</div><div class="mono">${esc(p.erpnext_url)}</div>
      <div>Issued</div><div>${esc(p.issued || '—')}</div>
      ${p.note ? `<div>Note</div><div>${esc(p.note)}</div>` : ''}` : ''}
      <div>ERPNext URL in Settings</div><div class="mono">${esc(st.configured_url || '—')}</div>
    </div>`;
}

function machineIdHtml(st) {
  return `<div class="field"><label>Machine ID of this computer</label>
      <div class="input-group"><input class="input mono" readonly value="${esc(st.machine_id)}" data-mid onclick="this.select()"><button type="button" class="btn" data-copy-mid>${icon('copy')} Copy</button></div>
      <div class="hint">Send the Machine ID and your ERPNext URL to your vendor to receive a license file. The license works only on this computer and only with that ERPNext URL.</div></div>`;
}

function licenseInstallHtml() {
  return `<div class="field"><label>License file</label>
      <div class="row"><button type="button" class="btn" data-lic-pick>${icon('upload')} Choose license file…</button><span class="muted small" data-lic-name>or paste its contents below</span></div>
      <input type="file" accept=".json,.lic,application/json" class="hidden" data-lic-file>
      <textarea class="input mt-1" rows="5" placeholder='{"payload": {...}, "code": "..."}' data-lic-text></textarea></div>
    <div class="alert danger hidden" data-lic-err>${icon('xCircle')}<div></div></div>
    <button type="button" class="btn btn-primary" data-lic-install>${icon('key')} Install license</button>`;
}

/* wires the Machine ID copy button and the install form inside `root` */
function bindLicenseForm(root, st, onInstalled) {
  root.querySelector('[data-copy-mid]')?.addEventListener('click', () => copyText(st.machine_id));
  const file = root.querySelector('[data-lic-file]');
  const text = root.querySelector('[data-lic-text]');
  root.querySelector('[data-lic-pick]').onclick = () => file.click();
  file.onchange = async () => {
    const f = file.files[0]; file.value = ''; if (!f) return;
    text.value = await f.text();
    root.querySelector('[data-lic-name]').textContent = f.name;
  };
  root.querySelector('[data-lic-install]').onclick = async (e) => {
    const err = root.querySelector('[data-lic-err]');
    err.classList.add('hidden');
    let lic;
    try { lic = JSON.parse(text.value.trim()); } catch {
      err.classList.remove('hidden'); err.querySelector('div').textContent = 'Choose a license file, or paste its full contents.'; return;
    }
    const btn = e.currentTarget; setBusy(btn, true, 'Installing…');
    try {
      const r = await api('/license/install', { method: 'POST', body: { license: lic } });
      toast(`License installed for ${r.payload.erpnext_url}.`, 'success');
      onInstalled(r);
    } catch (ex) {
      setBusy(btn, false);
      err.classList.remove('hidden'); err.querySelector('div').textContent = ex.message;
    }
  };
}

let licenseShown = false;
async function showLicenseScreen(st) {
  if (licenseShown) return; licenseShown = true;
  if (!st) { try { st = await api('/license'); } catch (e) { st = { machine_id: '?', reason: e.message }; } }
  $('#root').innerHTML = `
    <div class="login-wrap"><div class="card login-card" style="width:min(620px,100%)">
      <div class="brand"><div class="brand-logo">${icon('key')}</div><div><div class="brand-name">Biometric Attendance Sync</div><div class="brand-sub">License required</div></div></div>
      <div class="stack">
        <div class="alert warning">${icon('alert')}<div><div class="t">${st.payload ? 'The license is not valid' : 'No license installed'}</div>${esc(st.reason || '')}</div></div>
        ${machineIdHtml(st)}
        ${st.payload || st.configured_url ? `<div>${licenseDetailsHtml(st)}</div>` : ''}
        ${licenseInstallHtml()}
        <div class="hint">Installing a license sets the ERPNext URL in Settings to the licensed URL.</div>
        <div class="row"><span class="spacer"></span><button type="button" class="btn btn-sm btn-ghost" id="lic-logout">${icon('logout')} Log out</button></div>
      </div>
    </div></div>`;
  bindLicenseForm($('#root'), st, () => { location.hash = '#/settings/erpnext'; location.reload(); });
  api('/auth/status').then((a) => { if (!a.required) $('#lic-logout')?.remove(); }).catch(() => {});
  $('#lic-logout') && ($('#lic-logout').onclick = async () => { await api('/auth/logout', { method: 'POST' }).catch(() => {}); location.reload(); });
}
