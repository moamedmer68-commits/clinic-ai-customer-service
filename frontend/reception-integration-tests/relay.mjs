import { spawn } from "node:child_process";
import { createServer } from "node:http";

const container = process.env.CAREDESK_RECEPTION_CONTAINER;
if (!/^[a-f0-9]{64}$/.test(container ?? "")) throw new Error("Expected the disposable fixture container ID");

// Docker Desktop's published ports can be unavailable to Windows. Keep this
// relay on loopback and send test HTTP data over Docker exec stdin.
createServer(async (request, response) => {
  const chunks = [];
  for await (const chunk of request) chunks.push(chunk);
  const worker = spawn("docker", ["exec", "-i", container, "python", "-m", "tests.integration_013_014.forward_http"], {
    stdio: ["pipe", "pipe", "ignore"], windowsHide: true,
  });
  const fail = () => { if (!response.headersSent) response.writeHead(502).end(); };
  worker.on("error", fail);
  worker.stdin.on("error", fail);
  const output = [];
  worker.stdout.on("data", (chunk) => output.push(chunk));
  worker.on("close", (code) => {
    if (code !== 0 || response.headersSent) { fail(); return; }
    try {
      const result = JSON.parse(Buffer.concat(output).toString("utf8"));
      response.writeHead(result.status, result.headers).end(Buffer.from(result.body, "base64"));
    } catch {
      fail();
    }
  });
  worker.stdin.end(JSON.stringify({
    verb: request.method, url: request.url, headers: request.headers,
    body: Buffer.concat(chunks).toString("base64"),
  }));
}).listen(8024, "127.0.0.1");
