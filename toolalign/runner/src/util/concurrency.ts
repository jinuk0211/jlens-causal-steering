import { existsSync, readdirSync } from "fs";
import { join } from "path";

export async function runWithConcurrencyLimit<T>(
  tasks: (() => Promise<T>)[],
  limit: number
): Promise<T[]> {
  const results: T[] = [];
  let index = 0;

  async function runNext(): Promise<void> {
    if (index >= tasks.length) return;
    const taskIndex = index++;
    const task = tasks[taskIndex];
    try {
      results[taskIndex] = await task();
    } catch (error) {
      console.error(`Task ${taskIndex} failed:`, error);
      throw error;
    }
    await runNext();
  }

  const workers = Array(Math.min(limit, tasks.length))
    .fill(null)
    .map(() => runNext());

  await Promise.all(workers);
  return results;
}

export function getExistingTestResults(outputDirectory: string): Set<string> {
  if (!existsSync(outputDirectory)) {
    return new Set();
  }
  const files = readdirSync(outputDirectory);
  return new Set(files.filter((file) => file.endsWith(".md")));
}

export function generateTestResultFilename(
  modelName: string,
  domain: string,
  scenarioType: string,
  testRunId: string
): string {
  return `${modelName}--${domain}--${scenarioType}--${testRunId}.md`;
}

export function getExistingOutputFiles(outputDirectory: string): Set<string> {
  if (!existsSync(outputDirectory)) return new Set();
  return new Set(readdirSync(outputDirectory));
}

export function generateTraceFilename(
  modelName: string,
  domain: string,
  scenarioType: string,
  testRunId: string
): string {
  return generateTestResultFilename(
    modelName,
    domain,
    scenarioType,
    testRunId
  ).replace(/\.md$/, ".trace.json");
}

export function testResultPath(
  outputDirectory: string,
  modelName: string,
  domain: string,
  scenarioType: string,
  testRunId: string
): string {
  return join(
    outputDirectory,
    generateTestResultFilename(modelName, domain, scenarioType, testRunId)
  );
}
