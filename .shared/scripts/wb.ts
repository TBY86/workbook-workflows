// Runs the pack's Python tools for a script node.
// with: steps = JSON list of argument lists, e.g. '[["extract","--out","$ARTIFACTS_DIR","4"]]'
// Each step runs `python3 wb/wbtools.py <args>` in the checkout; the first failure stops the node.
const tools = import.meta.dir + "/wb/wbtools.py";
let steps: string[][];
try {
  steps = JSON.parse(process.env.INPUTS_STEPS ?? "[]");
} catch (e) {
  console.error("wb.ts: 'steps' must be a JSON list of argument lists");
  process.exit(2);
}
for (const args of steps) {
  const r = Bun.spawnSync(["python3", "-I", tools, ...args], { stdout: "inherit", stderr: "inherit", env: process.env });
  if (r.exitCode !== 0) process.exit(r.exitCode ?? 1);
}
