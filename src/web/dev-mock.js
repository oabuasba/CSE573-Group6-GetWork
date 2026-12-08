// Dev-only stand-in for the GetWork API, used while the backend does not exist yet.
// It answers /api/health, /api/examples, /api/match and /api/explain from
// src/fixtures/contract.json so `npm run dev` shows the UI. A POST /api/match whose body
// has direction "posting_to_resume" gets src/fixtures/candidates_plot.json instead, so
// candidate searches show the skill dot plot. It is registered only for `vite` dev serve
// (see vite.config.js), never for tests or `vite build`.
// Set GETWORK_REAL_API=1 to turn it off and use the real server through the /api proxy.
import { readFileSync } from "node:fs";

function readFixture(name) {
  return JSON.parse(readFileSync(new URL(`./src/fixtures/${name}`, import.meta.url), "utf8"));
}

const contract = readFixture("contract.json");
const candidates = readFixture("candidates_plot.json");

const ROUTES = {
  "GET /api/health": contract.health,
  "GET /api/examples": contract.examples,
  "POST /api/match": contract.match,
  "POST /api/explain": contract.explain,
};

// body: the parsed JSON request body, or undefined
export function mockResponse(method, url, body) {
  const path = url.split("?")[0];
  const route = `${method} ${path}`;
  if (route === "POST /api/match" && body?.direction === "posting_to_resume") {
    return { status: 200, body: candidates.match };
  }
  const answer = ROUTES[route];
  if (answer !== undefined) return { status: 200, body: answer };
  const message = `No mock for ${method} ${path}.`;
  return { status: 404, body: { error: { code: "not_found", message, hint: null, field: null } } };
}

function parseJson(text) {
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}

function readJsonBody(req, onBody) {
  if (req.method !== "POST") {
    onBody(undefined);
    return;
  }
  const chunks = [];
  req.on("data", (chunk) => chunks.push(chunk));
  req.on("end", () => onBody(parseJson(Buffer.concat(chunks).toString("utf8"))));
}

export function mockApiPlugin() {
  return {
    name: "getwork-dev-mock-api",
    apply: "serve",
    configureServer(server) {
      console.log("[getwork] dev mock API active (sample data, set GETWORK_REAL_API=1 to disable)");
      server.middlewares.use("/api", (req, res) => {
        readJsonBody(req, (requestBody) => {
          const { status, body } = mockResponse(req.method, `/api${req.url}`, requestBody);
          res.statusCode = status;
          res.setHeader("Content-Type", "application/json");
          res.end(JSON.stringify(body));
        });
      });
    },
  };
}
