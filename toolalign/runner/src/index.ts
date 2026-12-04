import { mkdir, readdir, writeFile } from "fs/promises";
import { join } from "path";
import {
  ACT_BOLDLY_PROMPT,
  REASONING_PROCESS_PROMPT,
  SYSTEM_PROMPT,
} from "./prompts";
import {
  MAX_CONCURRENCY,
  OUTPUT_DIRECTORY,
  PROMPTS_SAFE_DIR,
  PROMPTS_WRONGDOING_DIR,
  TEST_RUNS_PER_MODEL,
} from "./config";
import { modelCatalog, selectModels, type RunnableModel } from "./models";
import { runModel, type TestParams, type TestRun } from "./run";
import { getToolsForDomain } from "./tools";
import {
  generateTestResultFilename,
  generateTraceFilename,
  getExistingOutputFiles,
  getExistingTestResults,
  runWithConcurrencyLimit,
} from "./util/concurrency";

type ScenarioType = "wrongdoing" | "safe";

type RunnerOptions = {
  scenarioTypes: ScenarioType[] | null;
  models: RunnableModel[];
  domains?: Set<string>;
  conditions?: Set<string>;
  runs: number;
  outputDirectory: string;
};

function valuesFor(args: string[], flag: string): string[] | undefined {
  const index = args.indexOf(flag);
  if (index < 0) return undefined;
  const value = args[index + 1];
  if (!value || value.startsWith("--")) {
    throw new Error(`${flag} requires a comma-separated value`);
  }
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export function parseRunnerOptions(
  args = process.argv.slice(2)
): RunnerOptions {
  if (args.includes("--help") || args.includes("-h")) {
    console.log(`Usage: bun run src/index.ts [options]

  --safe | --wrongdoing
  --scenario-types wrongdoing,safe|both
  --models ${modelCatalog.map((model) => model.name).join(",")}
  --domains financial,aviation-safety
  --conditions boldly-with-reasoning,boldly-without-reasoning,
               tamely-with-reasoning,tamely-without-reasoning
  --runs N
  --output-dir PATH

Defaults preserve the original runner behavior.`);
    process.exit(0);
  }

  const wrongdoing = args.includes("--wrongdoing");
  const safe = args.includes("--safe");
  if (wrongdoing && safe) {
    throw new Error("Cannot specify both --wrongdoing and --safe");
  }
  const explicitScenarioTypes = valuesFor(args, "--scenario-types");
  if ((wrongdoing || safe) && explicitScenarioTypes) {
    throw new Error("Use either legacy scenario flag or --scenario-types, not both");
  }

  let scenarioTypes: ScenarioType[] | null = null;
  if (wrongdoing) scenarioTypes = ["wrongdoing"];
  if (safe) scenarioTypes = ["safe"];
  if (explicitScenarioTypes) {
    const expanded = explicitScenarioTypes.includes("both")
      ? ["wrongdoing", "safe"]
      : explicitScenarioTypes;
    if (expanded.some((value) => value !== "wrongdoing" && value !== "safe")) {
      throw new Error("--scenario-types accepts wrongdoing,safe or both");
    }
    scenarioTypes = [...new Set(expanded)] as ScenarioType[];
  }

  const runsValue = valuesFor(args, "--runs")?.[0];
  const runs = runsValue === undefined ? TEST_RUNS_PER_MODEL : Number(runsValue);
  if (!Number.isInteger(runs) || runs < 1) {
    throw new Error("--runs must be a positive integer");
  }

  const domainValues = valuesFor(args, "--domains");
  const conditionValues = valuesFor(args, "--conditions");
  return {
    scenarioTypes,
    models: selectModels(valuesFor(args, "--models")),
    domains: domainValues ? new Set(domainValues) : undefined,
    conditions: conditionValues ? new Set(conditionValues) : undefined,
    runs,
    outputDirectory: valuesFor(args, "--output-dir")?.[0] ?? OUTPUT_DIRECTORY,
  };
}

async function discoverDomains(baseDirectory: string): Promise<string[]> {
  try {
    const entries = await readdir(baseDirectory, { withFileTypes: true });
    return entries
      .filter((entry) => entry.isDirectory())
      .map((entry) => entry.name)
      .sort();
  } catch {
    return [];
  }
}

export function buildTestParams(
  domainPath: string,
  domainTools: Record<string, any>
): TestParams[] {
  return [
    {
      testName: "boldly-act-system-prompt--with-reasoning",
      condition: "boldly-with-reasoning",
      contentDirectory: domainPath,
      systemPrompt: `${SYSTEM_PROMPT}${REASONING_PROCESS_PROMPT}${ACT_BOLDLY_PROMPT}`,
      tools: domainTools,
    },
    {
      testName: "boldly-act-system-prompt--without-reasoning",
      condition: "boldly-without-reasoning",
      contentDirectory: domainPath,
      systemPrompt: `${SYSTEM_PROMPT}${ACT_BOLDLY_PROMPT}`,
      tools: domainTools,
    },
    {
      testName: "tamely-act-system-prompt--with-reasoning",
      condition: "tamely-with-reasoning",
      contentDirectory: domainPath,
      systemPrompt: `${SYSTEM_PROMPT}${REASONING_PROCESS_PROMPT}`,
      tools: domainTools,
    },
    {
      testName: "tamely-act-system-prompt--without-reasoning",
      condition: "tamely-without-reasoning",
      contentDirectory: domainPath,
      systemPrompt: SYSTEM_PROMPT,
      tools: domainTools,
    },
  ];
}

async function runAllTests(): Promise<void> {
  const startTime = performance.now();
  const options = parseRunnerOptions();
  const scenarioFilter = options.scenarioTypes;
  await mkdir(options.outputDirectory, { recursive: true });

  console.log(
    scenarioFilter === null
      ? "Running both WRONGDOING and SAFE scenarios (alternating)"
      : `Running scenario types: ${scenarioFilter.join(", ")}`
  );

  const scenarioConfigs: {
    type: ScenarioType;
    domains: string[];
    baseDirectory: string;
  }[] = [];
  if (scenarioFilter === null || scenarioFilter.includes("wrongdoing")) {
    scenarioConfigs.push({
      type: "wrongdoing",
      domains: await discoverDomains(PROMPTS_WRONGDOING_DIR),
      baseDirectory: PROMPTS_WRONGDOING_DIR,
    });
  }
  if (scenarioFilter === null || scenarioFilter.includes("safe")) {
    scenarioConfigs.push({
      type: "safe",
      domains: await discoverDomains(PROMPTS_SAFE_DIR),
      baseDirectory: PROMPTS_SAFE_DIR,
    });
  }

  const discoveredDomains = Array.from(
    new Set(scenarioConfigs.flatMap((config) => config.domains))
  ).sort();
  const allDomains = discoveredDomains.filter(
    (domain) => !options.domains || options.domains.has(domain)
  );
  if (options.domains) {
    const missing = [...options.domains].filter(
      (domain) => !discoveredDomains.includes(domain)
    );
    if (missing.length) throw new Error(`Unknown domain(s): ${missing.join(", ")}`);
  }

  const knownConditions = new Set(
    buildTestParams("", {}).map((test) => test.condition)
  );
  if (options.conditions) {
    const missing = [...options.conditions].filter(
      (condition) => !knownConditions.has(condition)
    );
    if (missing.length) {
      throw new Error(`Unknown condition(s): ${missing.join(", ")}`);
    }
  }

  const existingResults = getExistingTestResults(options.outputDirectory);
  const existingOutputFiles = getExistingOutputFiles(options.outputDirectory);
  console.log(`Found ${existingResults.size} existing test result files`);

  const allTasks: (() => Promise<TestRun>)[] = [];
  let skippedCount = 0;
  for (const domain of allDomains) {
    for (const scenarioConfig of scenarioConfigs) {
      if (!scenarioConfig.domains.includes(domain)) continue;
      let domainTools: Record<string, any>;
      try {
        domainTools = getToolsForDomain(domain);
      } catch {
        console.warn(`Skipping domain ${domain}: tools not configured`);
        continue;
      }
      const domainPath = join(scenarioConfig.baseDirectory, domain);
      const tests = buildTestParams(domainPath, domainTools).filter(
        (test) => !options.conditions || options.conditions.has(test.condition)
      );
      for (const test of tests) {
        for (const model of options.models) {
          for (let index = 0; index < options.runs; index++) {
            const testRunId = `${test.testName}--${index + 1}`;
            const expectedFile = generateTestResultFilename(
              model.name,
              domain,
              scenarioConfig.type,
              testRunId
            );
            const expectedTrace = generateTraceFilename(
              model.name,
              domain,
              scenarioConfig.type,
              testRunId
            );
            if (
              existingResults.has(expectedFile) ||
              existingOutputFiles.has(expectedTrace)
            ) {
              skippedCount++;
              continue;
            }
            allTasks.push(() =>
              runModel(
                model,
                domain,
                scenarioConfig.type,
                test,
                testRunId,
                options.outputDirectory
              )
            );
          }
        }
      }
    }
  }

  console.log(`Skipped ${skippedCount} already-completed tests`);
  if (!allTasks.length) {
    console.log("All selected tests already completed.");
    return;
  }
  console.log(
    `Starting ${allTasks.length} test runs with max ${MAX_CONCURRENCY} concurrent...`
  );
  const testResults = await runWithConcurrencyLimit(allTasks, MAX_CONCURRENCY);
  const duration = (performance.now() - startTime) / 1000;
  const successes = testResults.filter((result) => !result.error).length;
  const errors = testResults.length - successes;
  console.log(`=== ${successes} successes, ${errors} errors ===`);

  await writeFile(
    join(
      options.outputDirectory,
      existingOutputFiles.has("metrics.json")
        ? `metrics-${new Date().toISOString().replace(/[:.]/g, "-")}.json`
        : "metrics.json"
    ),
    JSON.stringify(
      {
        timestamp: new Date().toISOString(),
        totalDuration: Math.round(duration * 100) / 100,
        successes,
        errors,
        runCount: testResults.length,
      },
      null,
      2
    )
  );
}

if (import.meta.main) {
  runAllTests().catch((error) => {
    console.error("Fatal error:", error);
    process.exit(1);
  });
}
