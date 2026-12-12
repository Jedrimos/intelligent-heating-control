/**
 * 07_tab_curve.js
 * IHC Frontend – Room temperature curve tab ("Raumtemperatur-Kurve")
 * Contains: _renderCurve, _collectCurveRows, _drawCurve
 *
 * v2.9.0 – the curve is the weather correction on top of every room's own
 * Wohlfühltemperatur: 0 K at 10 °C outside (CURVE_REFERENCE_OUTDOOR), more when it is
 * colder (cold walls), less when it is warmer. It is edited as that correction in K and
 * stored as absolute points (anchor + correction), so the backend, the curve sensor and
 * older backups keep working - only the differences matter for the rooms.
 * A second column shows the same curve in °C for one example room (Wohlfühltemperatur +
 * correction) and can be edited as well - both columns stay in step.
 */
  _renderCurve(content) {
    const FLAT = [[-20, 1.5], [-10, 1.0], [0, 0.5], [10, 0], [20, -0.5]];
    const ct = this._stSuffix("sensor", "ihc_heizkurven_zieltemperatur");
    const ot = this._stSuffix("sensor", "ihc_aussentemperatur");
    const REF = Number.isFinite(parseFloat(ct?.attributes?.reference_outdoor)) ? parseFloat(ct.attributes.reference_outdoor) : 10;
    const r1 = v => Math.round(v * 10) / 10;
    const interp = (pts, x) => {           // pts: [{o, d}] sorted by o; clamped at both ends
      if (!pts.length) return 0;
      if (x <= pts[0].o) return pts[0].d;
      if (x >= pts[pts.length - 1].o) return pts[pts.length - 1].d;
      for (let i = 0; i < pts.length - 1; i++) {
        const lo = pts[i], hi = pts[i + 1];
        if (x >= lo.o && x <= hi.o) return hi.o === lo.o ? lo.d : lo.d + (x - lo.o) / (hi.o - lo.o) * (hi.d - lo.d);
      }
      return pts[pts.length - 1].d;
    };
    const saved = (ct?.attributes?.curve_points || [])
      .map(p => ({ o: parseFloat(p.outdoor_temp), d: parseFloat(p.target_temp) }))
      .filter(p => Number.isFinite(p.o) && Number.isFinite(p.d))
      .sort((p1, p2) => p1.o - p2.o);
    // absolute height of the stored curve at 10 °C - kept when saving
    const anchor = saved.length >= 2 ? r1(interp(saved, REF)) : 20.5;
    const startRows = saved.length >= 2
      ? saved.map(p => ({ o: p.o, d: r1(p.d - anchor) }))
      : FLAT.map(([o, d]) => ({ o, d }));
    if (!startRows.some(p => p.o === REF)) startRows.push({ o: REF, d: 0 });
    startRows.sort((p1, p2) => p1.o - p2.o);

    const fmtK = v => `${v > 0 ? "+" : v < 0 ? "−" : "±"}${Math.abs(v).toFixed(1)} K`;

    // Example room for the °C column: the one picked last, else the warmest room.
    const roomList = Object.values(this._getRoomData());
    const roomComfort = r => {
      const live = r.comfort_temp_entity ? parseFloat(this._st(r.comfort_temp_entity)?.state) : NaN;
      if (Number.isFinite(live)) return live;
      const v = parseFloat(r.comfort_temp);
      return Number.isFinite(v) ? v : null;
    };
    const examples = roomList.map(r => ({ id: r.entity_id, name: r.name, base: roomComfort(r) }))
      .filter(e => e.base != null);
    let ex = examples.find(e => e.id === this._lsGet("ihc_curve_room"))
      || examples.reduce((best, e) => (!best || e.base > best.base ? e : best), null)
      || { id: "", name: this._tr("Beispiel-Zimmer"), base: 21 };
    const absOf = d => r1(ex.base + d);

    const rowHtml = ({ o, d }) => {
      const fixed = o === REF;
      return `
      <tr${fixed ? ' class="curve-ref"' : ""}>
        <td><input type="number" class="curve-outdoor" value="${ihcEsc(o)}" step="1" min="-30" max="40"${fixed ? " readonly" : ""}> °C</td>
        <td><input type="number" class="curve-delta" value="${ihcEsc(fixed ? 0 : d)}" step="0.1" min="-10" max="10"${fixed ? " readonly" : ""}> K</td>
        <td><input type="number" class="curve-abs" value="${ihcEsc(absOf(fixed ? 0 : d))}" step="0.1"${fixed ? " readonly" : ""}> °C</td>
        <td>${fixed
          ? `<span class="curve-ref-tag" title="Bezugspunkt">📌<span class="curve-wide"> Bezugspunkt</span></span>`
          : `<button class="btn btn-danger btn-icon" data-action="del-row" title="Punkt löschen">✕</button>`}</td>
      </tr>`;
    };

    const otNum = ot ? parseFloat(ot.state) : NaN;
    const realCorr = parseFloat(ct?.attributes?.weather_correction);

    content.innerHTML = `
      <div class="card">
        <div class="card-title">📈 Raumtemperatur-Kurve – Wetter-Zuschlag</div>
        <div class="info-box">
          Die Temperatur stellst du <strong>pro Zimmer</strong> ein (Wohlfühltemperatur). Die Kurve legt nur fest,
          wie viel IHC bei Kälte draufgibt – kalte Wände fühlen sich kühler an. Bei ${ihcEsc(REF)} °C draußen ist
          der Zuschlag immer 0, ist es wärmer, senkt IHC etwas ab. Üblich sind +0,5 bis +1,5 K bei −10 °C.
          Rechts steht, was das für ein Zimmer in °C bedeutet – du kannst die Kurve auch dort eintragen,
          sie gilt dann für alle Zimmer gleichermaßen.
        </div>
        <div class="curve-example">
          <label for="curve-example">Beispiel-Zimmer:</label>
          ${examples.length ? `<select id="curve-example" class="form-select">${examples.map(e =>
            `<option value="${ihcEsc(e.id)}"${e.id === ex.id ? " selected" : ""}>${ihcEsc(e.name)} (${ihcEsc(e.base.toFixed(1))} °C)</option>`).join("")}</select>`
            : `<span>${ihcEsc(ex.name)} (${ihcEsc(ex.base.toFixed(1))} °C)</span>`}
        </div>
        <div class="curve-now" id="curve-now">
          Jetzt: draußen <strong>${Number.isFinite(otNum) ? ihcEsc(otNum.toFixed(1)) + " °C" : "—"}</strong>
          → Zuschlag <strong>${Number.isFinite(realCorr) ? ihcEsc(fmtK(realCorr)) : "—"}</strong>
        </div>
        <div class="curve-steep" id="curve-steep" hidden>
          <div id="curve-steep-text"></div>
          <button class="btn btn-secondary" id="curve-load-flat">📉 Empfohlene flache Kurve übernehmen</button>
        </div>
        <table class="curve-table">
          <thead><tr><th><span class="curve-wide">Außentemperatur</span><span class="curve-narrow">Außen</span></th>
            <th>Zuschlag</th><th id="curve-abs-head" class="curve-abs-head">${ihcEsc(ex.name)}</th><th></th></tr></thead>
          <tbody id="curve-rows">${startRows.map(rowHtml).join("")}</tbody>
        </table>
        <div class="btn-row">
          <button class="btn btn-secondary" id="add-curve-row">+ Punkt</button>
          <button class="btn btn-secondary" id="curve-reset-flat">↺ Empfohlene Kurve</button>
          <button class="btn btn-primary" id="save-curve">💾 Raumtemperatur-Kurve speichern</button>
        </div>
      </div>
      <div class="card">
        <div class="card-title">Vorschau</div>
        <canvas id="curve-canvas" width="700" height="260"
          style="max-width:100%;border:1px solid var(--divider-color,#e0e0e0);border-radius:8px"></canvas>
      </div>
      <div class="card">
        <div class="card-title">🏠 So warm wird es in deinen Zimmern</div>
        <p class="curve-sim-hint">
          Wohlfühltemperatur des Zimmers + Zuschlag der Kurve (ohne Zeitplan-Absenkung, Fenster oder Boost).
        </p>
        <div class="curve-sim-row">
          <label for="sim-outdoor">Draußen:</label>
          <input type="range" id="sim-outdoor" min="-20" max="25" step="0.5"
            value="${ihcEsc(Number.isFinite(otNum) ? Math.max(-20, Math.min(25, Math.round(otNum * 2) / 2)) : 0)}">
          <span id="sim-outdoor-val" class="curve-sim-val">0 °C</span>
          <span id="sim-corr-val" class="curve-sim-corr"></span>
        </div>
        <div id="sim-rooms" class="curve-sim-rooms"></div>
      </div>`;

    const tbody = content.querySelector("#curve-rows");
    const setRows = rows => {
      tbody.innerHTML = rows.map(rowHtml).join("");
      bindRows();
      refresh();
    };
    const refresh = () => {
      const pts = this._collectCurveRows(content).filter(p => p.ok).sort((p1, p2) => p1.o - p2.o);
      this._drawCurve(content, pts, REF);
      // steep-curve warning (the typical pre-2.9.0 curve was an absolute target and is too steep now)
      const cold = interp(pts, -10), warm = interp(pts, 20);
      const steep = cold > 2 || warm < -2;
      const box = content.querySelector("#curve-steep");
      box.hidden = !steep;
      if (steep) {
        const base = ex.base;
        content.querySelector("#curve-steep-text").textContent = cold > 2
          ? `⚠️ Sehr steile Kurve: bei −10 °C draußen heizt jedes Zimmer ${fmtK(r1(cold))} über seine Wohlfühltemperatur – ein Zimmer mit ${base.toFixed(1)} °C also auf ${(base + r1(cold)).toFixed(1)} °C. Üblich sind +0,5 bis +1,5 K. Bis Version 2.8 war die Kurve selbst die Zieltemperatur, dafür passte eine steile Kurve – jetzt nicht mehr.`
          : `⚠️ Sehr steile Kurve: bei 20 °C draußen senkt IHC jedes Zimmer um ${fmtK(r1(-warm)).replace("+", "")} ab. Üblich ist höchstens −1 K.`;
      }
      // per-room preview
      const x = parseFloat(content.querySelector("#sim-outdoor").value);
      const corr = r1(interp(pts, x));
      content.querySelector("#sim-outdoor-val").textContent = `${x.toFixed(1)} °C`;
      content.querySelector("#sim-corr-val").textContent = `Zuschlag ${fmtK(corr)}`;
      content.querySelector("#sim-rooms").innerHTML = roomList.length ? roomList.map(r => {
        const comfort = parseFloat(r.comfort_temp);
        const offset = parseFloat(r.room_offset) || 0;
        if (r.comfort_temp_entity) {
          return `<div class="curve-sim-room"><span>${this._esc(r.name)}</span><span class="curve-sim-note">folgt ${this._esc(r.comfort_temp_entity)}</span></div>`;
        }
        const floor = Math.max(parseFloat(r.min_temp) || 5, parseFloat(r.absolute_min_temp) || 0);
        const ceil = parseFloat(r.max_temp) || 30;
        const eff = Math.min(ceil, Math.max(floor, comfort + corr)) + offset;
        return `<div class="curve-sim-room">
          <span>${this._esc(r.name)}</span>
          <span class="curve-sim-note">${ihcEsc(comfort.toFixed(1))} °C${offset ? ` ${offset > 0 ? "+" : "−"} ${ihcEsc(Math.abs(offset).toFixed(1))} Versatz` : ""}</span>
          <strong>${ihcEsc(eff.toFixed(1))} °C</strong>
        </div>`;
      }).join("") : `<em class="curve-sim-note">Noch keine Zimmer angelegt.</em>`;
    };
    // K and °C column stay in step: typing in one updates the other
    const bindRow = row => {
      row.querySelector("[data-action='del-row']")?.addEventListener("click", () => { row.remove(); refresh(); });
      const di = row.querySelector(".curve-delta"), ai = row.querySelector(".curve-abs");
      row.querySelector(".curve-outdoor").addEventListener("input", refresh);
      di.addEventListener("input", () => {
        const d = parseFloat(di.value);
        if (Number.isFinite(d)) ai.value = absOf(d);
        refresh();
      });
      ai.addEventListener("input", () => {
        const a = parseFloat(ai.value);
        if (Number.isFinite(a)) di.value = r1(a - ex.base);
        refresh();
      });
    };
    const bindRows = () => [...tbody.rows].forEach(bindRow);
    bindRows();
    content.querySelector("#curve-example")?.addEventListener("change", ev => {
      ex = examples.find(e => e.id === ev.target.value) || ex;
      this._lsSet("ihc_curve_room", ex.id);
      content.querySelector("#curve-abs-head").textContent = ex.name;
      [...tbody.rows].forEach(row => {
        const d = parseFloat(row.querySelector(".curve-delta").value);
        if (Number.isFinite(d)) row.querySelector(".curve-abs").value = absOf(d);
      });
      refresh();
    });

    content.querySelector("#sim-outdoor").addEventListener("input", refresh);
    content.querySelector("#add-curve-row").addEventListener("click", () => {
      const used = new Set(this._collectCurveRows(content).map(p => p.o));
      const o = [-15, -5, 5, 15, -25, 25, 0, -10, -20, 20].find(v => !used.has(v)) ?? 5;
      const pts = this._collectCurveRows(content).filter(p => p.ok).sort((p1, p2) => p1.o - p2.o);
      const tr = document.createElement("tbody");
      tr.innerHTML = rowHtml({ o, d: r1(interp(pts, o)) });
      const row = tr.firstElementChild;
      const after = [...tbody.rows].find(rw => parseFloat(rw.querySelector(".curve-outdoor").value) > o);
      tbody.insertBefore(row, after || null);
      bindRow(row);
      refresh();
    });
    const loadFlat = () => setRows(FLAT.map(([o, d]) => ({ o, d })));
    content.querySelector("#curve-load-flat").addEventListener("click", () => {
      loadFlat();
      this._toast("Empfohlene Kurve geladen – mit „Speichern“ übernehmen");
    });
    content.querySelector("#curve-reset-flat").addEventListener("click", loadFlat);

    content.querySelector("#save-curve").addEventListener("click", async () => {
      const rows = this._collectCurveRows(content);
      tbody.querySelectorAll("input").forEach(i => i.classList.remove("invalid"));
      // mark only the field that is wrong: outdoor (range / used twice) or correction (range)
      const seen = new Set();
      let bad = 0;
      rows.forEach(p => {
        const oBad = !p.oOk || seen.has(p.o);
        seen.add(p.o);
        if (oBad) p.inputs.o?.classList.add("invalid");
        if (!p.dOk) [p.inputs.d, p.inputs.a].forEach(i => i?.classList.add("invalid"));
        if (oBad || !p.dOk) bad++;
      });
      if (bad) {
        this._toast("⚠️ Bitte die rot markierten Punkte prüfen (Außentemperatur −30 bis 40 °C, jede nur einmal; Zuschlag −10 bis +10 K)");
        return;
      }
      if (rows.length < 2) { this._toast("❌ Mindestens 2 Punkte erforderlich"); return; }
      const points = rows.sort((p1, p2) => p1.o - p2.o)
        .map(p => ({ outdoor_temp: p.o, target_temp: r1(anchor + (p.o === REF ? 0 : p.d)) }));
      if (await this._callService("update_global_settings", { heating_curve: { points } })) {
        this._toast("✓ Raumtemperatur-Kurve gespeichert");
      }
    });

    refresh();
  }

  /** Rows of the curve table: { o, d, ok, oOk, dOk, inputs: {o, d, a} } (o = outdoor °C,
   *  d = correction K). ±10 K: an old absolute curve (+5.5 K at −15 °C is common) must stay
   *  savable - the steep warning advises against it. */
  _collectCurveRows(content) {
    return [...content.querySelectorAll("#curve-rows tr")].map(tr => {
      const oi = tr.querySelector(".curve-outdoor"), di = tr.querySelector(".curve-delta");
      const o = parseFloat(oi?.value), d = parseFloat(di?.value);
      const oOk = Number.isFinite(o) && o >= -30 && o <= 40;
      const dOk = Number.isFinite(d) && d >= -10 && d <= 10;
      return { o, d, ok: oOk && dOk, oOk, dOk, inputs: { o: oi, d: di, a: tr.querySelector(".curve-abs") } };
    });
  }

  _drawCurve(content, pts, ref = 10) {
    const canvas = content.querySelector("#curve-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const W = canvas.width, H = canvas.height, PAD = 44;
    ctx.clearRect(0, 0, W, H);
    if (!pts || pts.length < 2) return;
    const minX = Math.min(-20, ...pts.map(p => p.o)) - 2;
    const maxX = Math.max(25, ...pts.map(p => p.o)) + 2;
    const minY = Math.min(-1, Math.floor(Math.min(...pts.map(p => p.d)))) - 0.5;
    const maxY = Math.max(2, Math.ceil(Math.max(...pts.map(p => p.d)))) + 0.5;
    const tx = v => PAD + ((v - minX) / (maxX - minX)) * (W - 2 * PAD);
    const ty = v => H - PAD - ((v - minY) / (maxY - minY)) * (H - 2 * PAD);
    const grid = "#e0e0e0", label = "#9e9e9e";
    ctx.lineWidth = 1; ctx.font = "11px sans-serif";
    for (let t = Math.ceil(minX / 5) * 5; t <= maxX; t += 5) {
      ctx.strokeStyle = grid; ctx.beginPath(); ctx.moveTo(tx(t), PAD); ctx.lineTo(tx(t), H - PAD); ctx.stroke();
      ctx.fillStyle = label; ctx.textAlign = "center"; ctx.fillText(t + "°", tx(t), H - 6);
    }
    const yStep = maxY - minY > 8 ? 2 : 1;
    for (let t = Math.ceil(minY); t <= maxY; t += yStep) {
      ctx.strokeStyle = t === 0 ? "#9e9e9e" : grid; ctx.lineWidth = t === 0 ? 1.5 : 1;
      ctx.beginPath(); ctx.moveTo(PAD, ty(t)); ctx.lineTo(W - PAD, ty(t)); ctx.stroke();
      ctx.fillStyle = label; ctx.textAlign = "right";
      ctx.fillText((t > 0 ? "+" : "") + t + " K", PAD - 5, ty(t) + 4);
    }
    // the curve itself, extended flat to the edges (the backend clamps there too)
    const grad = ctx.createLinearGradient(0, PAD, 0, H - PAD);
    grad.addColorStop(0, "#e53935"); grad.addColorStop(1, "#43a047");
    ctx.strokeStyle = grad; ctx.lineWidth = 2.5; ctx.beginPath();
    ctx.moveTo(tx(minX), ty(pts[0].d));
    pts.forEach(p => ctx.lineTo(tx(p.o), ty(p.d)));
    ctx.lineTo(tx(maxX), ty(pts[pts.length - 1].d));
    ctx.stroke();
    pts.forEach(p => {
      ctx.fillStyle = p.o === ref ? "#1e88e5" : "#e53935"; ctx.beginPath();
      ctx.arc(tx(p.o), ty(p.d), p.o === ref ? 6 : 5, 0, Math.PI * 2); ctx.fill();
    });
    // current outdoor temperature
    const ot = this._stSuffix("sensor", "ihc_aussentemperatur");
    const v = ot ? parseFloat(ot.state) : NaN;
    if (Number.isFinite(v) && v >= minX && v <= maxX) {
      ctx.strokeStyle = "#1e88e5"; ctx.lineWidth = 2; ctx.setLineDash([5, 4]);
      ctx.beginPath(); ctx.moveTo(tx(v), PAD); ctx.lineTo(tx(v), H - PAD); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#1e88e5"; ctx.font = "bold 11px sans-serif"; ctx.textAlign = "center";
      ctx.fillText(this._tr("Jetzt"), tx(v), PAD - 8);
    }
  }

