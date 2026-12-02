import { readFile, writeFile } from "node:fs/promises";
import { compile } from "json-schema-to-typescript";

const schemas = [
  "gateway.RegisterRequest", "gateway.RegisterResponse", "gateway.LoginRequest",
  "gateway.TokenResponse", "gateway.ProfileUpdate", "gateway.DiscoverRequest",
  "gateway.ValidateRequest", "gateway.RunAccepted", "gateway.IdeaWithVerdict",
  "gateway.IdeaVersionWithVerdict", "core.StudentProfile", "core.RunStatus",
  "core.RunEvent", "core.Verdict", "orchestrator.AnswerRequest",
  "orchestrator.ApproveRequest", "orchestrator.ChallengeResponse",
  "orchestrator.WhatIfApplyResponse", "orchestrator.WhatIfProposalsResponse",
  "profile.CompareResponse", "ops.OpsSummary", "kb.EvidenceResponse",
];

for (const schema of schemas) {
  const name = schema.split(".")[1];
  const source = JSON.parse(await readFile(new URL(
    `../../../libs/common/schemas/${schema}.json`, import.meta.url,
  ), "utf8"));
  // Pydantic emits draft 2020-12 definitions. The compiler also supports older definitions.
  const result = await compile(source, name, {
    bannerComment: "/* Generated from the common JSON Schema. Run npm run contracts. */",
    style: { singleQuote: false },
  });
  const path = new URL(`../src/contracts/${name}.ts`, import.meta.url);
  if (process.argv.includes("--check")) {
    if (await readFile(path, "utf8") !== result) {
      throw Error(`Stale TypeScript contract ${name}`);
    }
  } else {
    await writeFile(path, result);
  }
}
