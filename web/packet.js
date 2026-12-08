/* The local server supplies one rater's reviews and frozen codebook. */
const packet = JSON.parse(document.getElementById("assignment-data").textContent);
packet.units = shuffle(packet.units, packet.orderSeed);
const key = "packet:" + packet.token;
const root = document.getElementById("app");
const at = id => document.getElementById(id);
let work = {revision:0, index:0, answers:{}, final:null, created:now()};
let busy = false, dirty = false;

function submission(finalTime) {
  return {
    type:finalTime ? "rwb-return-v1" : "rwb-draft-v1",
    study:packet.study, phase:packet.phase, slot:packet.slot, token:packet.token,
    version:packet.version, submitted:finalTime, answers:Object.values(work.answers)
  };
}

async function persist(next) {
  next.revision = work.revision + 1;
  await saveWorkspace(key, next);
  work = next;
}

function finalScreen() {
  const slot = packet.slot + 1;
  const commands = [
    'git add studies/'+packet.study+'/'+packet.phase+'/returns/rater-'+slot+'.json',
    'git commit -m "Finalize rater '+slot+' ratings"',
    'git pull --rebase origin main',
    'git push origin main'
  ];
  return '<h1>Assignment complete</h1><p class="panelnote">After everyone finalizes, push your ratings from the repository folder.</p><pre class="textblock">'+esc(commands.join('\n'))+'</pre>';
}

function renderPacket() {
  const unit = packet.units[work.index], answer = work.answers[unit.id] || {};
  const count = Object.keys(work.answers).length, total = packet.units.length;
  const choices = [1,0].map(v => `<label class="choice"><input type="radio" name="label" value="${v}" required ${answer.label===v?'checked':''}> ${LABELS[v]}</label>`).join('');
  root.innerHTML = `
    <header class="packetHeader"><div class="barInner">${brand}
      <div class="barTools"><button id="codebook" class="btn tiny">${icon("book")} Codebook</button><span>${esc(packet.name)}</span></div>
    </div></header>
    <main class="packet">
      ${work.final ? finalScreen() : `
        <div class="progressLine"><span>${esc(packet.roundLabel || (packet.validation?"Validation round":packet.phase==="main"?"Main round":"Pilot round"))}</span><span role="status">${fmt(count)} of ${fmt(total)} labeled</span></div>
        <progress value="${count}" max="${total}" aria-label="Labeled reviews"></progress>
        <div class="reviewHead">
          <h1 id="reviewTitle" tabindex="-1">Review ${fmt(work.index+1)}</h1>
          <div class="pager"><button class="btn tiny" type="button" id="previous" ${!work.index?'disabled':''}>Previous</button>
          <button class="btn tiny" type="button" id="next" ${work.index===total-1?'disabled':''}>Next</button></div>
        </div>
        <div class="review textblock" tabindex="0" aria-label="Review text">${esc(unit.text)}</div>
        <form id="vote">
          <fieldset><legend>${esc(packet.book.question)}</legend><div class="choices">${choices}</div></fieldset>
          <div class="annotations">
            <label class="flag"><input type="checkbox" name="flag" ${answer.flag?'checked':''}> Flag for discussion</label>
            <details class="note" ${answer.note?'open':''}><summary>Coding note</summary>
              <textarea aria-label="Coding note" name="note" maxlength="4000">${esc(answer.note)}</textarea>
            </details>
          </div>
          <div class="actions"><button class="btn primary" type="submit">Save rating</button><span class="editStatus" id="editStatus" aria-live="polite"></span></div>
        </form>
        <p id="packetError" class="hint" role="alert" hidden></p>
        <footer class="packetFoot">
          <div class="backupTools"><button class="linkbtn" id="draft">Download progress</button><button class="linkbtn" id="restore">Restore progress</button></div>
          <button class="btn" id="finish" ${count<total?'disabled':''}>Finalize assignment</button>
          <input type="file" accept=".json" id="draftFile" hidden>
        </footer>`}
    </main>`;
  dirty = false;
  at("codebook").onclick = () => {
    const dialog = at("dialog");
    dialog.setAttribute("aria-labelledby","codebookTitle");
    const revised = work.final && packet.version === "M1";
    const book = revised ? defaultBook : packet.book;
    const version = revised ? "M2" : packet.version;
    const original = revised ? '<details><summary>Original assignment · M1</summary>'+bookView(packet.book)+'</details>' : "";
    dialog.innerHTML = `<div class="cardhead"><h2 id="codebookTitle">Codebook · ${esc(version)}</h2>
      <button class="btn tiny" type="button" id="closeBook">Close</button></div>
      <p class="small">${esc(packet.title)}</p>${bookView(book)}${original}`;
    dialog.showModal();
    at("closeBook").onclick = () => dialog.close();
  };
  if (work.final) return;

  const canLeave = () => !dirty || confirm("Discard unsaved edits to this review?");
  async function change(action, message="") {
    if (busy) return;
    busy = true;
    const form = at("vote");
    form.inert = true;
    try {
      await action();
      renderPacket();
      if (!work.final) {
        at("editStatus").textContent = message;
        at("reviewTitle").focus({preventScroll:true});
        window.scrollTo(0,0);
      }
    } catch (error) {
      at("packetError").textContent = error.message;
      at("packetError").hidden = false;
    } finally {
      form.inert = false;
      busy = false;
    }
  }
  at("vote").oninput = () => {
    dirty = true;
    at("editStatus").textContent = "Unsaved edits";
  };
  at("vote").onsubmit = event => {
    event.preventDefault();
    const fields = new FormData(event.target);
    change(async () => {
      const next = copy(work);
      next.answers[unit.id] = {id:unit.id, label:Number(fields.get("label")), note:fields.get("note"), flag:fields.has("flag"), time:now()};
      const unseen = packet.units.findIndex((u,i) => i>work.index && !next.answers[u.id]);
      const remaining = unseen<0 ? packet.units.findIndex(u => !next.answers[u.id]) : unseen;
      next.index = remaining<0 ? work.index : remaining;
      await persist(next);
    }, "Rating saved");
  };
  for (const [id,step] of [["previous",-1],["next",1]]) {
    at(id).onclick = () => { if (canLeave()) change(() => persist({...work,index:work.index+step})); };
  }
  at("draft").onclick = () => {
    if (dirty) {
      at("editStatus").textContent = "Save your edits before downloading progress.";
      return;
    }
    fileDownload("rater-"+(packet.slot+1)+"-progress.json",JSON.stringify(submission(null),null,2));
  };
  at("restore").onclick = () => { if (canLeave()) at("draftFile").click(); };
  at("draftFile").onchange = event => {
    const file = event.target.files[0];
    event.target.value = "";
    if (file) change(async () => {
      const d = JSON.parse(await file.text());
      if (d.type!=="rwb-draft-v1" || d.token!==packet.token || d.study!==packet.study || d.version!==packet.version ||
          d.phase!==packet.phase || d.slot!==packet.slot || !Array.isArray(d.answers))
        throw Error("This progress file belongs to another assignment.");
      const incoming = new Set(d.answers.map(a=>a.id));
      validVotes(d.answers,packet.units.filter(u=>incoming.has(u.id)));
      const answers = {...work.answers};
      for (const a of d.answers) {
        if (answers[a.id] && JSON.stringify(answers[a.id])!==JSON.stringify(a))
          throw Error("This file conflicts with saved ratings. Keep both copies. Use a separate clone to inspect this backup.");
        answers[a.id] = a;
      }
      await persist({...work,answers,index:Math.max(0,packet.units.findIndex(u=>!answers[u.id]))});
    },"Progress restored");
  };
  at("finish").onclick = () => {
    if (canLeave() && confirm("Lock your "+total+" ratings and write them to this checkout?")) change(async () => {
      validVotes(Object.values(work.answers),packet.units);
      const finalTime = now();
      await localAction("final",submission(finalTime));
      work = {...work,final:finalTime};
    });
  };
}

window.onbeforeunload = event => { if (dirty) { event.preventDefault(); event.returnValue=""; } };
(async () => {
  try {
    if (packet.previous) {
      work.answers = Object.fromEntries(packet.previous.answers.map(a => [a.id, a]));
      work.final = packet.previous.submitted;
    } else {
      const saved = await readWorkspace(key);
      if (saved) work = saved;
    }
    renderPacket();
  } catch (error) {
    root.innerHTML = '<main class="packet"><h1>Assignment unavailable</h1><p role="alert">'+esc(error.message)+'</p><p>Restart the rater command in the same clone and reload.</p></main>';
  }
})();
