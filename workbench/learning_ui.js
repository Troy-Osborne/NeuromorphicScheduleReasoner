"use strict";
(() => {
  const el = id => document.getElementById(id);
  const pad = el("pad"), ctx = pad.getContext("2d");
  const colors = ["#318e87","#d98248"];
  let session = {version:1,seed:7,size:8,rows:[],trained:false};
  let nodes = Learning.grow(session.seed,session.size);

  function result(points, predictor) {
    if (!points.length) return "no examples";
    const correct = points.filter(p => predictor(p) === p.label).length;
    return correct + "/" + points.length;
  }
  function redraw() {
    const cells = 40, step = pad.width/cells;
    for (let j=0; j<cells; j++) for (let i=0; i<cells; i++) {
      const b = Learning.predict(nodes,2*(i+.5)/cells-1,1-2*(j+.5)/cells);
      ctx.fillStyle = colors[Number(b>=.5)];
      ctx.globalAlpha = .22 + .65*Math.abs(2*b-1);
      ctx.clearRect(i*step,j*step,step,step);
      ctx.fillRect(i*step,j*step,step,step);
    }
    ctx.globalAlpha = 1;
    for (const row of session.rows) {
      const x = (row.x+1)*pad.width/2, y = (1-row.y)*pad.height/2;
      ctx.fillStyle = colors[row.label];
      ctx.strokeStyle = "white";
      ctx.beginPath();
      if (row.split === "teach") ctx.arc(x,y,5,0,Math.PI*2);
      else ctx.rect(x-5,y-5,10,10);
      ctx.fill(); ctx.stroke();
    }
    const teach = session.rows.filter(r => r.split === "teach");
    const check = session.rows.filter(r => r.split === "check");
    const prediction = r => Number(Learning.predict(nodes,r.x,r.y)>=.5);
    const majority = Number(teach.filter(r => r.label === 1).length > teach.length/2);
    el("score").textContent = (session.trained ? "Trained" : "Untrained") +
      " · seed " + session.seed + " · " + session.size + " hidden units. Teaching agreement: " +
      result(teach,prediction) + ". Check agreement: " + result(check,prediction) +
      ". Teaching-majority baseline on checks: " + (teach.length ? result(check,() => majority) : "unavailable") + ".";
    el("probe").textContent = "";
  }
  function apply(next) {
    Learning.validate(next);
    if (typeof next.trained !== "boolean") throw Error("Missing training state.");
    const network = next.trained ? Learning.train(next) : Learning.grow(next.seed,next.size);
    session = next;
    nodes = network;
    el("seed").value = next.seed;
    el("size").value = next.size;
    redraw();
  }
  function feedback(action) {
    try { el("status").textContent = action() || ""; }
    catch (err) { el("status").textContent = err.message; }
  }
  function editRows(rows, teachingChanged) {
    const reset = session.trained && teachingChanged;
    if (teachingChanged) {
      apply({...session,rows,trained:false});
    } else {
      session = Learning.validate({...session,rows});
      redraw();
    }
    return reset ? "Teaching set changed. Train again to fit the new examples." : "Examples updated.";
  }
  function record(x,y) {
    const split = el("split").value;
    const row = {x,y,split,label:Number(el("label").value)};
    return editRows([...session.rows,row],split === "teach");
  }
  function location(e) {
    const rect = pad.getBoundingClientRect();
    const axis = n => Math.max(-1,Math.min(1,Math.round(n*100)/100));
    return [axis(2*(e.clientX-rect.left)/rect.width-1),axis(1-2*(e.clientY-rect.top)/rect.height)];
  }
  pad.onclick = e => feedback(() => record(...location(e)));
  pad.onpointermove = e => {
    const [x,y] = location(e);
    el("probe").textContent = "("+x+", "+y+") · B output "+Learning.predict(nodes,x,y).toFixed(3);
  };
  el("record").onclick = () => feedback(() => record(el("x").valueAsNumber,el("y").valueAsNumber));
  el("undo").onclick = () => feedback(() => {
    const last = session.rows.at(-1);
    return last ? editRows(session.rows.slice(0,-1),last.split==="teach") : "No points to undo.";
  });
  el("grow").onclick = () => feedback(() => {
    apply({...session,seed:el("seed").valueAsNumber,size:el("size").valueAsNumber,trained:false});
    return "Network grown. Record examples or train on the existing teaching set.";
  });
  el("train").onclick = () => feedback(() => { apply({...session,trained:true}); return "Training complete."; });
  el("save").onclick = () => {
    const blob = new Blob([JSON.stringify(session,null,2)],{type:"application/json"});
    const url = URL.createObjectURL(blob), a = document.createElement("a");
    a.href = url; a.download = "nsr-teaching-session.json"; a.click();
    setTimeout(() => URL.revokeObjectURL(url),1000);
  };
  el("restore").onchange = async e => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      if (file.size > 1024*1024) throw Error("Session exceeds 1 MiB.");
      const restored = JSON.parse(await file.text());
      apply(restored);
      el("status").textContent = "Session restored.";
    } catch (err) { el("status").textContent = err.message; }
    finally { e.target.value = ""; }
  };
  redraw();
})();
