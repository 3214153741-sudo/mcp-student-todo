const $ = id => document.getElementById(id);
const status = text => { $("status").textContent = text; $("status").classList.remove("error"); };
const fail = text => { $("status").textContent = text; $("status").classList.add("error"); };

async function receiverBase() {
  const value = $("receiver").value.trim().replace(/\/$/, "");
  const url = new URL(value);
  const local = url.protocol === "http:" && ["127.0.0.1", "localhost"].includes(url.hostname);
  if (!local && url.protocol !== "https:") throw new Error("在线接收地址必须使用 HTTPS。");
  return value;
}

async function getToken(base) {
  const saved = await chrome.storage.local.get(["token", "tokenBase"]);
  if (saved.token && saved.tokenBase === base) return saved.token;
  const response = await fetch(base + "/extension/token", { headers: { "X-Study-Extension": "1" } });
  if (!response.ok) throw new Error("无法连接学业管家，请先启动桌面程序。");
  const data = await response.json();
  if (!data.token) throw new Error("接收服务未就绪。");
  await chrome.storage.local.set({ token: data.token, tokenBase: base });
  return data.token;
}

$("extract").addEventListener("click", async () => {
  $("extract").disabled = true;
  try {
    status("正在读取当前页面……");
    const base = await receiverBase();
    await chrome.storage.local.set({ receiver: base });
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || !/^https:\/\/.*\.(chaoxing|zhihuishu)\.com\//.test(tab.url || "")) {
      throw new Error("请先打开学习通或智慧树的课程、作业、通知或考试页面。");
    }
    const [{ result: page }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id }, files: ["content.js"]
    });
    if (!page || !page.text) throw new Error("没有读到页面内容，请确认页面已加载完成。");
    const token = await getToken(base);
    status("正在送入待确认列表……");
    const response = await fetch(base + "/extension/import", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Study-Token": token, "X-Study-Extension": "1" },
      body: JSON.stringify(page)
    });
    if (response.status === 401) {
      await chrome.storage.local.remove(["token", "tokenBase"]);
      throw new Error("连接已更新，请再点一次提取。");
    }
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "导入失败，请稍后重试。");
    status(`已收到 ${data.element_count} 个相关元素。请回到学业管家「导入」页面，用 AI 整理后核对保存。`);
  } catch (error) {
    fail(error.message || "导入失败。");
  } finally {
    $("extract").disabled = false;
  }
});

chrome.storage.local.get("receiver").then(data => { if (data.receiver) $("receiver").value = data.receiver; });
