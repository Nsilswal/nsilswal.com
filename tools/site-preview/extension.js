const vscode = require("vscode");
const cp = require("child_process");
const http = require("http");
const path = require("path");
const fs = require("fs");

const PORT = 8000;
const BASE = `http://localhost:${PORT}`;
let panel = null;
let server = null;
let out = null;

function siteRoot() {
  for (const f of vscode.workspace.workspaceFolders || []) {
    if (fs.existsSync(path.join(f.uri.fsPath, "dev.py"))) return f.uri.fsPath;
  }
  return null;
}

function urlFor(doc) {
  if (!doc) return BASE + "/";
  const file = doc.uri.fsPath;
  const dir = path.basename(path.dirname(file));
  const name = path.basename(file, ".html");
  if (!file.endsWith(".html")) return null;
  if (dir === "posts" || dir === "drafts") return `${BASE}/${name.replace(/^\d{4}-\d{2}-\d{2}-/, "")}.html`;
  if (dir === "pages") return `${BASE}/${name}.html`;
  return null;
}

function ping() {
  return new Promise((resolve) => {
    const req = http.get(`${BASE}/__version`, (res) => { res.resume(); resolve(res.statusCode === 200); });
    req.on("error", () => resolve(false));
    req.setTimeout(800, () => { req.destroy(); resolve(false); });
  });
}

async function ensureServer(root) {
  if (await ping()) return true;
  out = out || vscode.window.createOutputChannel("Site Preview");
  const python = process.platform === "win32" ? "python" : "python3";
  server = cp.spawn(python, ["dev.py"], { cwd: root, env: { ...process.env, PYTHONUNBUFFERED: "1" } });
  server.stdout.on("data", (d) => out.append(d.toString()));
  server.stderr.on("data", (d) => { out.append(d.toString()); });
  server.on("exit", (code) => { out.appendLine(`dev.py exited (${code})`); server = null; });
  for (let i = 0; i < 40; i++) {
    if (await ping()) return true;
    await new Promise((r) => setTimeout(r, 250));
  }
  out.show(true);
  vscode.window.showErrorMessage("Site Preview: dev.py did not start. See the Site Preview output.");
  return false;
}

function html(url) {
  return `<!doctype html><html><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; frame-src http://localhost:${PORT}; script-src 'unsafe-inline'; style-src 'unsafe-inline';">
<style>html,body,iframe{margin:0;padding:0;width:100%;height:100%;border:0;background:#fff}</style></head>
<body><iframe id="f" src="${url}"></iframe>
<script>
  const f = document.getElementById("f");
  window.addEventListener("message", (e) => { if (e.data && e.data.url && f.src !== e.data.url) f.src = e.data.url; });
</script></body></html>`;
}

async function open() {
  const root = siteRoot();
  if (!root) return vscode.window.showErrorMessage("Site Preview: no dev.py in this workspace.");
  if (!(await ensureServer(root))) return;
  const url = urlFor(vscode.window.activeTextEditor && vscode.window.activeTextEditor.document) || BASE + "/";
  if (panel) {
    panel.reveal(vscode.ViewColumn.Beside, true);
    panel.webview.postMessage({ url });
    return;
  }
  panel = vscode.window.createWebviewPanel("sitePreview", "Preview", { viewColumn: vscode.ViewColumn.Beside, preserveFocus: true },
    { enableScripts: true, retainContextWhenHidden: true });
  panel.webview.html = html(url);
  panel.onDidDispose(() => { panel = null; });
}

function stop() {
  if (server) { server.kill(); server = null; }
}

function activate(context) {
  context.subscriptions.push(
    vscode.commands.registerCommand("sitePreview.open", open),
    vscode.commands.registerCommand("sitePreview.stop", stop),
    vscode.window.onDidChangeActiveTextEditor((ed) => {
      if (!panel || !ed) return;
      const url = urlFor(ed.document);
      if (url) panel.webview.postMessage({ url });
    })
  );
}

function deactivate() { stop(); }

module.exports = { activate, deactivate };
