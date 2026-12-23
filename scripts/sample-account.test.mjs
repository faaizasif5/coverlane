import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import { after, before, test } from "node:test";

import { createSampleAccount, SAMPLE_ACCOUNT } from "./sample-account.mjs";

let answer;
let url;
const requests = [];
const server = createServer((request, response) => {
  requests.push(request.url);
  response.writeHead(answer.status).end(answer.body);
});

before(async () => {
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  url = `http://127.0.0.1:${server.address().port}`;
});
after(() => server.close());

test("creates the account", async () => {
  answer = { status: 200, body: "{}" };
  await createSampleAccount(url, "key");
  assert.deepEqual(requests, ["/auth/v1/admin/users"]);
});

test("accepts an account that already exists", async () => {
  answer = { status: 422, body: '{"error_code":"email_exists"}' };
  await createSampleAccount(url, "key");
});

test("reports any other answer", async () => {
  for (answer of [
    { status: 401, body: '{"error_code":"no_authorization"}' },
    { status: 502, body: "<html>" },
  ]) {
    await assert.rejects(createSampleAccount(url, "key"), new RegExp(String(answer.status)));
  }
});

test("refuses every address that is not local", async () => {
  for (const address of ["https://project.supabase.co", "http://127.0.0.1.evil.example"]) {
    await assert.rejects(createSampleAccount(address, "key"), /only be created on this computer/);
  }
});

test("the account belongs to the sample organization", () => {
  assert.ok(readFileSync("supabase/sample.sql", "utf8").includes(SAMPLE_ACCOUNT.id));
});
