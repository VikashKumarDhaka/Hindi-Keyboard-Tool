/* Vetting Letter Tool v3 — Frontend JS */
(function () {
  'use strict';
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));

  /* ─── Step navigation ─── */
  let currentStep = 1;
  function showStep(n) {
    $$('.step-section').forEach(s => s.classList.add('hidden'));
    const target = document.getElementById('step' + n);
    if (target) target.classList.remove('hidden');
    $$('.step-item').forEach(item => {
      const sn = parseInt(item.dataset.step);
      item.classList.toggle('active', sn === n);
      item.classList.toggle('done', sn < n);
    });
    currentStep = n;
    const ms = document.getElementById('mainScroll');
    if (ms) ms.scrollTo({ top: 0, behavior: 'smooth' });
    buildPreview();
    updateObsCount();
  }

  document.addEventListener('click', e => {
    const nb = e.target.closest('[data-next-step]');
    if (nb) { showStep(parseInt(nb.dataset.nextStep)); return; }
    const pb = e.target.closest('[data-prev-step]');
    if (pb) { showStep(parseInt(pb.dataset.prevStep)); return; }
    const si = e.target.closest('.step-item[data-step]');
    if (si) { e.preventDefault(); showStep(parseInt(si.dataset.step)); return; }
  });

  /* ─── Observation Library toggle ─── */
  function initLibToggle() {
    const hdr = document.getElementById('obsLibHeader');
    const body = document.getElementById('obsLibBody');
    const chev = document.getElementById('obsLibChevron');
    if (!hdr || !body) return;
    hdr.addEventListener('click', () => {
      const isHidden = body.classList.toggle('hidden');
      if (chev) chev.classList.toggle('open', !isHidden);
    });
  }

  /* ─── Modal project switcher ─── */
  function initModals() {
    const btnSwitch = document.getElementById('btnSwitchProject');
    const modal = document.getElementById('modalProjectSwitch');
    const btnClose = document.getElementById('btnCloseModal');
    if (btnSwitch && modal) btnSwitch.addEventListener('click', () => modal.classList.remove('hidden'));
    if (btnClose && modal) btnClose.addEventListener('click', () => modal.classList.add('hidden'));
    if (modal) modal.addEventListener('click', e => { if (e.target === modal) modal.classList.add('hidden'); });
    $$('.modal-tab').forEach(tab => {
      tab.addEventListener('click', () => {
        const target = tab.dataset.mtab;
        $$('.modal-tab').forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        $$('.mtab-panel').forEach(p => p.classList.toggle('active', p.id === 'mtab-' + target));
      });
    });
  }

  /* ─── Edit project modal ─── */
  window.openEditProject = function (id, name, app, branch) {
    document.getElementById('editProjectId').value = id;
    document.getElementById('editProjectName').value = name;
    document.getElementById('editAppName').value = app;
    document.getElementById('editBranchName').value = branch;
    document.getElementById('modalEditProject').classList.remove('hidden');
    document.getElementById('modalProjectSwitch').classList.add('hidden');
  };
  const closeEditBtn = document.querySelector('#modalEditProject .modal-close');
  if (closeEditBtn) closeEditBtn.addEventListener('click', () => document.getElementById('modalEditProject').classList.add('hidden'));

  /* ─── Alert auto-dismiss ─── */
  $$('.alert').forEach(a => {
    if (a.classList.contains('alert-success')) setTimeout(() => a.remove(), 5000);
  });

  /* ─── Observation editor ─── */
  function initObsEditor() {
    const badge = document.getElementById('obsEditorBadge');
    const box = document.getElementById('obsEditorBox');
    const clearBtn = document.getElementById('btnClearObs');
    const form = document.getElementById('obsEditorForm');

    document.addEventListener('click', e => {
      const btn = e.target.closest('.btn-edit-obs');
      if (!btn) return;
      const d = btn.dataset;
      if ($('#obsId')) $('#obsId').value = d.id;
      if ($('#obsTitle')) $('#obsTitle').value = d.title;
      if ($('#obsCategory')) $('#obsCategory').value = d.category;
      if ($('#obsDescription')) $('#obsDescription').value = d.description;
      if ($('#obsOrder')) $('#obsOrder').value = d.sort_order;
      if ($('#obsActive')) $('#obsActive').checked = d.active === 'true';
      if (badge) { badge.className = 'obs-editor-badge'; badge.textContent = '\u270f\ufe0f Editing: ' + d.title; }
      if (box) box.classList.add('editing');
      const body = document.getElementById('obsLibBody');
      const chev = document.getElementById('obsLibChevron');
      if (body && body.classList.contains('hidden')) {
        body.classList.remove('hidden');
        if (chev) chev.classList.add('open');
      }
      box && box.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    if (clearBtn) {
      clearBtn.addEventListener('click', () => {
        if (badge) { badge.className = 'obs-editor-badge'; badge.textContent = '\u2795 New observation'; }
        if (box) box.classList.remove('editing');
        if ($('#obsId')) $('#obsId').value = '';
        if (form) form.reset();
      });
    }

    const modeEl = document.getElementById('obsImgMode');
    if (modeEl) {
      const toggleManual = () => {
        const manualEl = document.querySelector('.obs-img-manual-fields');
        if (manualEl) manualEl.classList.toggle('hidden', modeEl.value !== 'manual');
      };
      modeEl.addEventListener('change', toggleManual);
      toggleManual();
    }
  }

  /* ─── Per-row image mode toggles ─── */
  function initRowImageModes() {
    $$('#obsRows .obs-row').forEach(row => {
      const sel = row.querySelector('.img-mode-sel');
      const manual = row.querySelector('.img-manual');
      if (!sel || !manual) return;
      sel.addEventListener('change', () => {
        if (sel.value === 'manual') { manual.classList.remove('hidden'); manual.style.display = 'flex'; }
        else { manual.classList.add('hidden'); manual.style.display = ''; }
      });
    });
  }

  /* ─── Repeaters ─── */
  function initRepeaters() {
    document.addEventListener('click', e => {
      const addBtn = e.target.closest('[data-add-to]');
      if (addBtn) {
        const containerId = addBtn.dataset.addTo;
        const type = addBtn.dataset.type || 'text';
        const fieldName = addBtn.dataset.fieldName || '';
        const container = document.getElementById(containerId);
        if (!container) return;
        const row = document.createElement('div');
        row.style.opacity = '0';
        if (type === 'textarea') {
          row.className = 'rep-row';
          row.innerHTML = '<textarea name="' + fieldName + '" rows="3" style="flex:1" placeholder="Enter paragraph..."></textarea><button type="button" class="rep-del" title="Remove">\xd7</button>';
        } else if (type === 'chrono') {
          row.className = 'rep-row chrono-rep';
          row.innerHTML = '<input type="text" name="chronology_date" placeholder="e.g. 01 Jan 2025"><input type="text" name="chronology_activity" placeholder="Activity description"><button type="button" class="rep-del" title="Remove">\xd7</button>';
        } else {
          row.className = 'rep-row';
          row.innerHTML = '<input type="text" name="' + fieldName + '" placeholder="Enter value"><button type="button" class="rep-del" title="Remove">\xd7</button>';
        }
        container.appendChild(row);
        requestAnimationFrame(() => { row.style.transition = 'opacity .15s'; row.style.opacity = '1'; });
        row.querySelector('input, textarea') && row.querySelector('input, textarea').focus();
        schedulePreview();
        return;
      }
      const del = e.target.closest('.rep-del');
      if (del) {
        const row = del.closest('.rep-row');
        if (!row) return;
        const container = row.parentElement;
        if (container && container.querySelectorAll('.rep-row').length <= 1) return;
        row.style.transition = 'opacity .15s, transform .15s';
        row.style.opacity = '0'; row.style.transform = 'translateX(6px)';
        setTimeout(() => { row.remove(); schedulePreview(); }, 160);
      }
    });
  }

  /* ─── Chronology toggle ─── */
  function initChronologyToggle() {
    const toggle = document.getElementById('chronoToggle');
    const body = document.getElementById('chronoBody');
    if (!toggle || !body) return;
    const update = () => { body.classList.toggle('hidden', !toggle.checked); schedulePreview(); };
    toggle.addEventListener('change', update);
    update();
  }

  /* ─── Drag-and-drop obs rows ─── */
  let dragSrc = null;
  function initDragDrop() {
    const tbody = document.getElementById('obsRows');
    if (!tbody) return;
    tbody.addEventListener('dragstart', e => {
      const row = e.target.closest('.obs-row:not(.obs-locked)');
      if (!row) { e.preventDefault(); return; }
      dragSrc = row; row.classList.add('dragging'); e.dataTransfer.effectAllowed = 'move';
    });
    tbody.addEventListener('dragend', () => {
      if (dragSrc) { dragSrc.classList.remove('dragging'); dragSrc = null; }
      syncObsOrder(); buildPreview();
    });
    tbody.addEventListener('dragover', e => {
      e.preventDefault();
      if (!dragSrc) return;
      const after = getDragTarget(tbody, e.clientY);
      if (after === null) tbody.appendChild(dragSrc); else tbody.insertBefore(dragSrc, after);
    });
    syncObsOrder();
  }

  function getDragTarget(tbody, clientY) {
    return $$('.obs-row:not(.dragging)', tbody).reduce((closest, row) => {
      const box = row.getBoundingClientRect();
      const offset = clientY - box.top - box.height / 2;
      if (offset < 0 && offset > closest.offset) return { offset, element: row };
      return closest;
    }, { offset: -Infinity, element: null }).element;
  }

  function syncObsOrder() {
    const ids = $$('#obsRows .obs-row').map(r => r.dataset.obsId);
    const el = document.getElementById('selectedObsOrder');
    if (el) el.value = JSON.stringify(ids);
    updateObsCount();
  }

  /* ─── Obs count ─── */
  function updateObsCount() {
    const regular = $$('#obsRows input[type="checkbox"][name^="obs_use_"]:not(:disabled)').filter(i => i.checked).length;
    const locked = $$('#obsRows .obs-locked').length;
    const total = regular + locked;
    const badge = document.getElementById('sidebarObsCount');
    if (badge) badge.textContent = total + ' selected';
    const final = document.getElementById('obsCountFinal');
    if (final) final.textContent = total;
  }

  document.addEventListener('change', e => {
    if (e.target.matches('#obsRows input[type="checkbox"]')) {
      syncObsOrder(); updateObsCount(); schedulePreview();
    }
  });

  /* ─── Delete observations (bulk + select-all) ─── */
  function initDeleteObs() {
    // Select-all checkbox
    const selectAll = document.getElementById('chkSelectAll');
    if (selectAll) {
      selectAll.addEventListener('change', () => {
        document.querySelectorAll('.lib-row-chk').forEach(chk => { chk.checked = selectAll.checked; });
      });
    }
    document.addEventListener('change', e => {
      if (!e.target.classList.contains('lib-row-chk')) return;
      const sa = document.getElementById('chkSelectAll');
      if (!sa) return;
      const all = document.querySelectorAll('.lib-row-chk');
      const checked = document.querySelectorAll('.lib-row-chk:checked');
      sa.indeterminate = checked.length > 0 && checked.length < all.length;
      sa.checked = all.length > 0 && checked.length === all.length;
    });

    // Bulk delete button
    const btnBulk = document.getElementById('btnBulkDelete');
    if (btnBulk) {
      btnBulk.addEventListener('click', () => {
        const checked = Array.from(document.querySelectorAll('.lib-row-chk:checked'));
        if (!checked.length) { alert('Please check at least one observation to delete.'); return; }
        const names = checked.map(chk => {
          const row = chk.closest('tr');
          return row ? ((row.querySelector('strong') || {}).textContent || 'item') : 'item';
        });
        if (!confirm('Delete ' + checked.length + ' observation(s)?\n\n' + names.join('\n') + '\n\nThis cannot be undone.')) return;
        const form = document.getElementById('bulkDeleteForm');
        if (!form) return;
        form.querySelectorAll('input[name="obs_ids"]').forEach(el => el.remove());
        checked.forEach(chk => {
          const inp = document.createElement('input');
          inp.type = 'hidden'; inp.name = 'obs_ids'; inp.value = chk.value;
          form.appendChild(inp);
        });
        form.submit();
      });
    }

    // Single delete fallback (btn-delete-obs)
    document.addEventListener('click', e => {
      const btn = e.target.closest('.btn-delete-obs');
      if (!btn) return;
      const title = btn.dataset.obsTitle || 'this observation';
      if (!confirm('Delete "' + title + '" from the library?\nThis cannot be undone.')) return;
      const form = document.getElementById('obsDeleteForm');
      if (!form) return;
      document.getElementById('obsDeleteId').value = btn.dataset.obsId;
      document.getElementById('obsDeleteProject').value = btn.dataset.project || '';
      form.submit();
    });
  }

  /* ══════════════════════════════════════════════════════
     LIVE PREVIEW — fully reactive, shows uploaded images
     Rebuilds on: every input change, file upload, step nav,
     drag-drop reorder, checkbox toggle, repeater add/remove
  ══════════════════════════════════════════════════════ */
  const _uploadedImages = {};   // { obs_id: [{name, dataUrl}, ...] }
  let _previewTimer = null;

  function schedulePreview(immediate) {
    clearTimeout(_previewTimer);
    const st = document.getElementById('previewStatus');
    if (st) { st.textContent = 'Updating\u2026'; st.className = 'preview-status stale'; }
    _previewTimer = setTimeout(buildPreview, immediate ? 0 : 280);
  }

  function handleImageUpload(obsId, files) {
    if (!files || !files.length) { delete _uploadedImages[obsId]; schedulePreview(true); return; }
    const arr = new Array(files.length).fill(null);
    _uploadedImages[obsId] = arr;
    let done = 0;
    Array.from(files).forEach((file, idx) => {
      const reader = new FileReader();
      reader.onload = ev => {
        arr[idx] = { name: file.name, dataUrl: ev.target.result };
        if (++done === files.length) schedulePreview(true);
      };
      reader.readAsDataURL(file);
    });
  }

  function initLivePreview() {
    // Watch the main generate form
    const form = document.getElementById('generateForm');
    if (form) {
      form.addEventListener('input', () => schedulePreview());
      form.addEventListener('change', e => {
        const t = e.target;
        if (t.type === 'file' && t.name && t.name.startsWith('obs_images_')) {
          handleImageUpload(t.name.replace('obs_images_', ''), t.files);
          return;
        }
        schedulePreview();
      });
    }
  }

  function buildPreview() {
    const box = document.getElementById('previewDoc');
    if (!box) return;

    const vlt = window._vlt || {};
    const LABELS = 'ABCDEFGHJKLMNOPQRSTUVWXYZ'; // skip I

    // HTML escape
    const e = s => String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    const blank = '<div class="pv-blank"></div>';
    const pg  = s => '<p class="pv-p">' + s + '</p>';

    // Read a single named field from the generate form
    const v = name => {
      const el = document.querySelector('#generateForm [name="' + name + '"]');
      return el ? (el.value || '').trim() : '';
    };
    // Read all values for a repeated field
    const vList = name => $$('#generateForm [name="' + name + '"]').map(el => (el.value || '').trim()).filter(Boolean);

    // Fields
    const iterNum   = parseInt(v('iteration_number')) || (vlt.nextIteration || 1);
    const iterRoman = toRoman(iterNum);
    const tele      = v('tele_number')       || '000000';
    const branch    = v('branch_name')       || 'Name of Branch';
    const apt       = v('apartment')         || 'Apartment';
    const bldg      = v('building')          || 'Building';
    const city      = v('city')              || 'City';
    const pin       = v('pin')               || 'PIN';
    const letNo     = v('letter_number')     || 'Letter Number';
    const letDate   = v('letter_date')       || 'Date';
    const appName   = v('app_name')          || 'APP NAME';
    const resp      = v('responsible_person')|| 'Responsible Person';
    const desig     = v('designation')       || 'Designation';
    const appt      = v('appointment')       || 'Appointment';
    const receivers = vList('receiver_branches');
    const copytos   = vList('copy_to_branches');
    const refs      = vList('reference_letters');
    const bodyParas = vList('body_paragraphs');

    // Chronology
    const chronoToggle = document.getElementById('chronoToggle');
    const hasChrono    = !!(chronoToggle && chronoToggle.checked);
    const chronoDates  = $$('#generateForm [name="chronology_date"]').map(el => el.value.trim());
    const chronoActs   = $$('#generateForm [name="chronology_activity"]').map(el => el.value.trim());
    const chronoRows   = chronoDates.map((d,i) => ({date:d, act:chronoActs[i]||''})).filter(r => r.date || r.act);

    // Observations
    const obsRowEls = $$('#obsRows .obs-row');
    const selObs = obsRowEls.filter(r => {
      if (r.classList.contains('obs-locked')) return true;
      const cb = r.querySelector('input[type="checkbox"][name^="obs_use_"]');
      return cb && cb.checked;
    });

    let appIdx = hasChrono ? 1 : 0;
    const obsData = selObs.map((row, i) => {
      const obsId    = row.dataset.obsId || '';
      const title    = ((row.querySelector('.obs-t') || {}).textContent || '').trim();
      const descFull = ((row.querySelector('.obs-d') || {}).textContent || '').replace(/\u2026$/, '').trim();
      const appCb    = row.querySelector('input[name^="obs_appendix_"]');
      const hasApp   = appCb ? (appCb.checked || appCb.disabled) : true;
      const isLocked = row.classList.contains('obs-locked');
      let label = '';
      if (hasApp) { label = 'Appendix ' + LABELS[appIdx % LABELS.length]; appIdx++; }
      return { num: i+1, title, descFull, label, hasApp, isLocked, obsId,
               imgs: _uploadedImages[obsId] || null };
    });

    // ────────────────────────────────────────────────
    // PAGE 1 — Main Letter
    // ────────────────────────────────────────────────
    let html = '<div class="pv-page">';

    // First-page header
    html += '<div class="pv-page-header">';
    html += '<div class="pv-restricted-top">RESTRICTED</div>';
    html += '<div class="pv-iteration-line">ITERATION - ' + e(iterRoman) + '</div>';
    html += '</div>';
    html += '<div class="pv-hline"></div>';

    // Tele
    html += '<p class="pv-p">Tele: <strong>' + e(tele) + '</strong></p>' + blank;

    // Address block
    html += pg(e(branch)) + pg(e(apt)) + pg(e(bldg));
    html += pg(e(city) + ' - ' + e(pin)) + blank;

    // Letter number + date
    html += '<p class="pv-p pv-letno"><span>' + e(letNo) + '</span><span>' + e(letDate) + '</span></p>' + blank;

    // Receivers (bold)
    if (receivers.length) {
      receivers.forEach(r => { html += '<p class="pv-p"><strong>' + e(r) + '</strong></p>'; });
    } else {
      html += '<p class="pv-p pv-missing">[No receivers — add in Step 2]</p>';
    }
    html += blank + blank;

    // App name
    html += '<p class="pv-p pv-center"><strong>ARCHETURE &amp; LAYOUT VETTING OF WEB APPLICATION: ' + e(appName) + '</strong></p>';
    html += blank + blank;

    // References
    html += pg('Please reference the following:-') + blank;
    if (refs.length) refs.forEach(r => { html += pg(e(r)); });
    else html += '<p class="pv-p pv-missing">[No references — add in Step 2]</p>';
    html += blank;

    // Body paragraphs
    if (bodyParas.length) bodyParas.forEach(p => { html += pg(e(p)); });
    html += blank;

    // Standard intro
    html += pg('Points observed during vetting of the application including recommendation are given in succeeding paras and a presentation of the same has been shared with application sponsor for early rectification.');
    html += blank;

    // Observation table
    if (obsData.length) {
      html += '<table class="pv-table">';
      html += '<thead><tr>';
      html += '<th class="pv-th pv-tc" style="width:60px">S. No.</th>';
      html += '<th class="pv-th">Observation</th>';
      html += '<th class="pv-th pv-tc" style="width:90px">Remarks</th>';
      html += '</tr></thead><tbody>';
      obsData.forEach(o => {
        html += '<tr>';
        html += '<td class="pv-td pv-tc">3.' + o.num + '</td>';
        html += '<td class="pv-td">' + e(o.title) + '</td>';
        html += '<td class="pv-td pv-tc"><strong>' + e(o.label) + '</strong></td>';
        html += '</tr>';
      });
      html += '</tbody></table>';
    } else {
      html += '<div class="pv-no-obs">\u26a0 No observations selected \u2014 go to Step 3</div>';
    }

    html += blank + blank + blank;

    // Sign-off
    html += pg('(' + e(resp) + ')') + pg(e(desig)) + pg(e(appt)) + pg('for CEO') + blank;

    // Enclosure + Copy to
    html += '<p class="pv-p"><strong>Enclosure</strong> : As above</p>' + blank;
    html += '<p class="pv-p"><strong>Copy to :-</strong></p>' + blank;
    if (copytos.length) copytos.forEach(c => { html += '<p class="pv-p"><strong>' + e(c) + '</strong></p>'; });
    else html += '<p class="pv-p pv-missing">[No copy-to — add in Step 2]</p>';

    html += '<div class="pv-hline" style="margin-top:14px"></div>';
    html += '<div class="pv-restricted-top" style="margin-top:4px">RESTRICTED</div>';
    html += '</div>'; // /pv-page

    // ────────────────────────────────────────────────
    // APPENDIX — Chronology
    // ────────────────────────────────────────────────
    if (hasChrono) {
      html += '<div class="pv-page-break" data-label="\u2014 New Page \u2014"></div>';
      html += '<div class="pv-page">';
      html += '<div class="pv-appendix-heading">Appendix A</div>';
      html += '<div class="pv-appendix-ref">(Ref Para 3 of ' + e(branch) + ' letter No ' + e(letNo) + ' Date ' + e(letDate) + ')</div>' + blank;
      if (chronoRows.length) {
        html += '<table class="pv-chrono-table"><thead><tr>';
        html += '<th class="pv-chrono-th" style="width:40px">Ser No</th>';
        html += '<th class="pv-chrono-th" style="width:130px">Date</th>';
        html += '<th class="pv-chrono-th">Activity</th>';
        html += '</tr></thead><tbody>';
        chronoRows.forEach((row, idx) => {
          html += '<tr>';
          html += '<td class="pv-chrono-td pv-tc">' + (idx+1) + '</td>';
          html += '<td class="pv-chrono-td">' + e(row.date) + '</td>';
          html += '<td class="pv-chrono-td">' + e(row.act) + '</td>';
          html += '</tr>';
        });
        html += '</tbody></table>';
      } else {
        html += '<p class="pv-missing">[Add chronology rows in Step 2]</p>';
      }
      html += '</div>';
    }

    // ────────────────────────────────────────────────
    // APPENDIX — Observations
    // ────────────────────────────────────────────────
    obsData.filter(o => o.hasApp && o.label).forEach(o => {
      html += '<div class="pv-page-break" data-label="\u2014 New Page \u2014"></div>';
      html += '<div class="pv-page">';

      // Heading + ref line
      html += '<div class="pv-appendix-heading">' + e(o.label) + '</div>';
      html += '<div class="pv-appendix-ref">(Ref Para 3 S.No. 3.' + o.num + ' of ' + e(branch) + ' letter No ' + e(letNo) + ' Date ' + e(letDate) + ')</div>';
      html += blank;

      // Description
      if (o.descFull) {
        html += '<p class="pv-appendix-body"><strong>' + e(o.title) + ':</strong>&nbsp; ' + e(o.descFull) + '</p>';
      } else {
        html += '<p class="pv-appendix-body"><strong>' + e(o.title) + '</strong></p>';
      }
      html += blank;

      // Images
      if (o.imgs && o.imgs.length) {
        o.imgs.forEach((img, ii) => {
          if (ii > 0) {
            // Each extra image on a new "page"
            html += '<div class="pv-page-break" data-label="\u2014 ' + e(o.label) + ' Continued \u2014"></div>';
            html += '<div class="pv-page">';
            html += '<div class="pv-appendix-heading">' + e(o.label) + ' - Continued</div>';
            html += '<div class="pv-appendix-ref">(Ref Para 3 S.No. 3.' + o.num + ' of ' + e(branch) + ' letter No ' + e(letNo) + ' Date ' + e(letDate) + ')</div>' + blank;
          }
          if (img && img.dataUrl) {
            html += '<div class="pv-appendix-img">';
            html += '<img src="' + img.dataUrl + '" alt="' + e(img.name) + '" style="max-width:100%;max-height:340px;display:block;margin:0 auto">';
            html += '<div style="font-size:10px;color:#999;margin-top:4px;text-align:center">' + e(img.name) + '</div>';
            html += '</div>';
          }
          if (ii > 0) html += '</div>'; // close extra pv-page
        });
      } else if (o.isLocked) {
        html += '<div class="pv-img-placeholder">\uD83D\uDD12 Mitigated observation \u2014 images from previous iteration</div>';
      } else {
        html += '<div class="pv-img-placeholder">\uD83D\uDCF7 Upload screenshots in Step 3 to preview them here</div>';
      }

      html += '</div>'; // /pv-page
    });

    html += '<div class="pv-footer-note">\u2713 Preview mirrors the DOCX structure. Dashed lines represent page breaks.</div>';
    box.innerHTML = html;

    // Update status
    const st = document.getElementById('previewStatus');
    if (st) { st.textContent = 'Up to date'; st.className = 'preview-status'; }
  }

  function toRoman(n) {
    if (!n || n <= 0) return 'I';
    const vals = [[1000,'M'],[900,'CM'],[500,'D'],[400,'CD'],[100,'C'],[90,'XC'],[50,'L'],[40,'XL'],[10,'X'],[9,'IX'],[5,'V'],[4,'IV'],[1,'I']];
    let r = '';
    for (const [v, s] of vals) { while (n >= v) { r += s; n -= v; } }
    return r;
  }

  /* ─── Form submit ─── */
  function initFormSubmit() {
    const form = document.getElementById('generateForm');
    const btn = document.getElementById('btnGenerate');
    if (!form) return;
    form.addEventListener('submit', () => {
      syncObsOrder();
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = '\u23f3 Generating\u2026';
        setTimeout(() => { btn.disabled = false; btn.innerHTML = '<span>\uD83D\uDCC4</span> Generate & Download DOCX'; }, 12000);
      }
    });
  }

  /* ─── Init ─── */
  document.addEventListener('DOMContentLoaded', () => {
    initLibToggle();
    initModals();
    initObsEditor();
    initRowImageModes();
    initRepeaters();
    initChronologyToggle();
    initDragDrop();
    initDeleteObs();
    initLivePreview();
    initFormSubmit();
    syncObsOrder();
    updateObsCount();
    showStep(1);
  });

})();
