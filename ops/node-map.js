(() => {
  "use strict";
  const map = document.getElementById("node-map");
  const all = (selector, scope = map) => Array.from(scope.querySelectorAll(selector));
  const objects = all(".nm-obj");
  const kinds = all(".nm-choice");
  const panels = all(".nm-focus");
  const root = map.querySelector(".nm-root");
  const route = map.querySelector("#node-route");
  const input = map.querySelector("#node-search");
  const results = map.querySelector("#node-results");
  const index = [...objects, ...all("[data-doc]")];
  const link = (node, title) => {
    const a = document.createElement("a");
    a.textContent = title;
    a.href = node.getAttribute("href");
    return a;
  };
  const selected = () => objects.find(a => "#" + a.id === location.hash) || objects[0];
  const currentType = a => kinds.find(k => k.dataset.type === a.dataset.kind);
  function update() {
    const a = selected(), k = currentType(a);
    for (const item of [...objects, ...kinds]) {
      if (item === a || item === k) item.setAttribute("aria-current", "true");
      else item.removeAttribute("aria-current");
    }
    route.replaceChildren(link(root, root.textContent), " › ", link(k, k.firstChild.textContent),
      " › ", a.querySelector("b").textContent, "　·　→ 나가는 관계　← 들어오는 관계");
  }
  function search() {
    const terms = input.value.trim().toLowerCase().split(/\s+/);
    results.replaceChildren();
    results.hidden = !terms[0];
    if (results.hidden) return;
    for (const item of index) {
      const text = (item.dataset.search || item.dataset.doc).toLowerCase();
      if (terms.every(t => text.includes(t))) {
        results.append(link(item, item.dataset.doc || item.dataset.object + " · " + item.querySelector("b").textContent));
      }
    }
    if (!results.childElementCount) results.textContent = "일치하는 객체나 문서가 없습니다.";
  }
  function clear() {
    input.value = "";
    search();
  }
  input.parentElement.hidden = false;
  input.addEventListener("input", search);
  results.addEventListener("click", e => {
    if (e.target.closest("a")) setTimeout(clear, 0);
  });
  document.addEventListener("keydown", e => {
    if (e.altKey || e.ctrlKey || e.metaKey || e.isComposing) return;
    if (e.key === "/" && e.target !== input && map.getClientRects().length) {
      e.preventDefault();
      input.focus();
      return;
    }
    if (input.parentElement.contains(e.target)) {
      if (e.key === "Escape") {
        clear();
        input.focus();
      } else if (e.key === "Enter" && e.target === input && results.firstElementChild) {
        results.firstElementChild.click();
      } else if (["ArrowDown", "ArrowUp"].includes(e.key)) {
        const list = [input, ...all("a", results)];
        e.preventDefault();
        list[(list.indexOf(e.target) + (e.key === "ArrowDown" ? 1 : -1) + list.length) % list.length].focus();
      }
      return;
    }
    if (!e.key.startsWith("Arrow") || !e.target.closest(".nm-tree")) return;
    const a = selected();
    const columns = [[root], kinds, objects.filter(o => o.dataset.kind === a.dataset.kind),
      all("a", panels.find(p => p.dataset.focus === a.dataset.object))];
    const col = columns.findIndex(c => c.includes(e.target));
    if (col < 0) return;
    const row = columns[col], pos = row.indexOf(e.target);
    let next;
    if (e.key === "ArrowRight" && col < 3) {
      if (col === 1 || col === 2) e.target.click();
      next = [currentType(a), document.getElementById(e.target.hash.slice(1)), columns[3][0]][col];
      if (col === 2) next = panels.find(p => p.dataset.focus === e.target.dataset.object).querySelector("a");
    } else if (e.key === "ArrowLeft") next = [null, root, currentType(a), a][col];
    else if (e.key === "ArrowDown" || e.key === "ArrowUp")
      next = row[(pos + (e.key === "ArrowDown" ? 1 : -1) + row.length) % row.length];
    if (next) {
      e.preventDefault();
      next.focus();
    }
  });
  window.addEventListener("hashchange", update);
  update();
})();
