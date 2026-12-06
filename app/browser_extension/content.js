// Read-only, on-demand extraction. Never collect cookies, credentials or storage.
(() => {
  const clean = value => (value || "").replace(/[\t\r ]+/g, " ").replace(/\n\s*\n+/g, "\n").trim();
  const blocked = "script,style,noscript,svg,canvas,video,audio,nav,header,footer,input,textarea,select";
  const irrelevant = /^(?:\d{1,2}:\d{2}(?::\d{2})?(?:\s*\/\s*\d{1,2}:\d{2}(?::\d{2})?)?|\d+%|高清|流畅|标清|中文|倍速|\d(?:\.\d+)?X?|播放|暂停|全屏|音量|静音|关闭|X)$/i;
  const relevant = /作业|考试|截止|结束|提交|任务|课程|通知|章节|测验|考查|起止|开放时间|未提交|已提交|待完成|已完成|成绩|教师|老师/;
  const seen = new Set();
  const elements = [];

  function add(node, kind) {
    if (!node || node.closest(blocked) || node.matches(blocked)) return;
    const text = clean(node.innerText || node.textContent);
    if (!text || text.length < 2 || irrelevant.test(text)) return;
    const link = node.tagName === "A" ? node.href : node.closest("a")?.href || node.querySelector("a")?.href || "";
    const item = { kind, text: text.slice(0, 4000) };
    const id = node.getAttribute("data-id") || node.getAttribute("data-workid") || node.getAttribute("id") || "";
    if (id) item.id = id.slice(0, 100);
    if (link) item.link = link;
    const signature = JSON.stringify([text, link]);
    if (seen.has(signature)) return;
    seen.add(signature);
    elements.push(item);
  }

  // Prefer semantic rows/cards/links over the whole document, avoiding video controls.
  document.querySelectorAll("tr,li,dd,article,[class*='work'],[class*='exam'],[class*='task'],[class*='homework'],[class*='notice'],[class*='course'],[class*='chapter'],[id*='work'],[id*='exam']").forEach(node => {
    const text = clean(node.innerText);
    if (text.length <= 4000 && relevant.test(text)) add(node, node.tagName.toLowerCase());
  });
  document.querySelectorAll("a[href]").forEach(node => {
    if (relevant.test(clean(node.innerText) + " " + node.href)) add(node, "link");
  });
  document.querySelectorAll("p,span,div,td,th,h1,h2,h3,h4,label,time").forEach(node => {
    if (node.children.length <= 3 && relevant.test(clean(node.innerText))) add(node, "field");
  });

  const title = clean(document.querySelector("h1")?.innerText || document.title).slice(0, 200);
  const clone = document.body.cloneNode(true);
  clone.querySelectorAll(blocked + ",[class*='player'],[class*='video'],[class*='control'],[id*='player'],[id*='video']").forEach(node => node.remove());
  const text = clean(clone.innerText).split("\n").filter(line => !irrelevant.test(line)).join("\n").slice(0, 40000);
  const payload = { url: location.href, title, text, elements: elements.slice(0, 300), captured_at: new Date().toISOString() };
  // Keep free-text notifications useful even when no recognized card exists.
  return payload;
})()
